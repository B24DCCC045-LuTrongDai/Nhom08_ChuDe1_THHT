"""Dịch vụ đồng bộ một chiều thông tin định danh sinh viên từ Academic sang LMS.

Luồng xử lý chính:
    1. Gọi `GET /students` từ Academic để lấy danh sách sinh viên.
    2. Kiểm tra tính hợp lệ từng bản ghi qua `validators.validate_student`.
    3. Đối chiếu với LMS qua `GET /students/<id>`:
       - 404: gọi `POST /students` để thêm mới (retry khi lỗi mạng/timeout).
       - 200: so sánh 3 trường (`full_name`, `email`, `class_name`):
         + Khớp hoàn toàn -> ghi log `SKIPPED`, không gọi PUT thừa.
         + Có sai lệch -> gọi `PUT /students/<id>` chỉ gửi 3 trường đồng bộ.
    4. Ghi nhật ký chi tiết theo định dạng chuẩn và in tổng kết lượt chạy.
"""

from __future__ import annotations

import sys
import time
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol

import requests

# Hỗ trợ chạy trực tiếp: `python sync_service/sync.py` từ thư mục gốc dự án.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sync_service.config import SyncConfig, load_config
from sync_service.validators import validate_student

SYNC_FIELDS: tuple[str, ...] = ("full_name", "email", "class_name")
STATUS_SUCCESS = "SUCCESS"
STATUS_FAILED = "FAILED"
STATUS_SKIPPED = "SKIPPED"
STATUS_REJECTED = "REJECTED"


class HttpClientProtocol(Protocol):
    """Giao diện tối thiểu tương thích với module `requests` để dễ mock khi kiểm thử."""

    def get(self, url: str, **kwargs: Any) -> requests.Response: ...
    def post(self, url: str, **kwargs: Any) -> requests.Response: ...
    def put(self, url: str, **kwargs: Any) -> requests.Response: ...


@dataclass
class SyncSummary:
    """Kết quả tổng hợp sau một lượt chạy đồng bộ."""

    run_id: str
    total: int = 0
    success: int = 0
    failed: int = 0
    skipped: int = 0
    rejected: int = 0
    log_file: Path | None = None

    @property
    def summary_line(self) -> str:
        """Chuỗi tổng kết chuẩn để in ra console và ghi vào cuối tệp log."""
        log_name = self.log_file.name if self.log_file else "N/A"
        return (
            f"SUMMARY | run_id={self.run_id} | TOTAL={self.total} | "
            f"SUCCESS={self.success} | FAILED={self.failed} | "
            f"SKIPPED={self.skipped} | REJECTED={self.rejected} | log={log_name}"
        )


def _configure_console_encoding() -> None:
    """Tránh lỗi UnicodeEncodeError trên terminal Windows khi in ký tự tiếng Việt."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except OSError:
                pass


def generate_run_id(now: datetime | None = None) -> str:
    """Sinh mã `run_id` duy nhất cho mỗi lượt đồng bộ (timestamp + UUID ngắn)."""
    current = now or datetime.now()
    short_uuid = uuid.uuid4().hex[:6]
    return f"{current.strftime('%Y%m%d_%H%M%S')}_{short_uuid}"


def _normalize_value(value: Any) -> str:
    """Chuẩn hóa giá trị chuỗi về dạng sạch để so sánh và gửi payload."""
    if value is None:
        return ""
    return str(value).strip()


def _extract_student_id(record: Any) -> str:
    """Lấy `student_id` an toàn phục vụ ghi log, kể cả khi bản ghi bị lỗi."""
    if isinstance(record, Mapping):
        raw_id = record.get("student_id")
        if isinstance(raw_id, str) and raw_id.strip():
            return raw_id.strip()
        if raw_id is not None and str(raw_id).strip():
            return str(raw_id).strip()
    return "<MISSING_ID>"


def _extract_invalid_fields(errors: list[str]) -> str:
    """Rút trích tên trường bị lỗi từ danh sách thông báo của validator."""
    fields: list[str] = []
    for err in errors:
        for candidate in ("student_id", "full_name", "email"):
            if candidate in err and candidate not in fields:
                fields.append(candidate)
    return ",".join(fields) if fields else "record"


def format_log_line(
    *,
    timestamp: str,
    run_id: str,
    student_id: str,
    field: str,
    change: str,
    status: str,
    message: str,
) -> str:
    """Định dạng một dòng log đúng chuẩn:
    `thời điểm | run_id | student_id | trường | giá trị cũ -> giá trị mới | trạng thái | thông báo`.
    """
    return (
        f"{timestamp} | {run_id} | {student_id} | {field} | "
        f"{change} | {status} | {message}"
    )


def _extract_error_message(response: requests.Response) -> str:
    """Đọc thông báo lỗi từ JSON hoặc text response của API."""
    try:
        body = response.json()
        if isinstance(body, Mapping) and "error" in body:
            return str(body["error"])
    except ValueError:
        pass
    text = getattr(response, "text", "") or ""
    return text.strip()[:200] or f"HTTP {response.status_code}"


def _request_with_retry(
    method_fn: Callable[..., requests.Response],
    url: str,
    *,
    timeout: float,
    max_retries: int,
    retry_backoff: float,
    json_payload: dict[str, Any] | None = None,
) -> tuple[requests.Response | None, str | None, int]:
    """Thực hiện HTTP request có cơ chế retry khi gặp ConnectionError, Timeout hoặc HTTP 5xx.

    Returns:
        `(response, error_message, attempts_used)`:
        - Nếu nhận được HTTP status < 500 (200, 201, 400, 404...): trả về `(response, None, attempt)`.
        - Nếu hết số lần thử vì lỗi mạng/timeout/5xx hoặc lỗi request khác: trả `(None, error_msg, attempts)`.
    """
    total_attempts = max(1, max_retries)
    last_error = "Khong xac dinh"

    for attempt in range(1, total_attempts + 1):
        try:
            kwargs: dict[str, Any] = {"timeout": timeout}
            if json_payload is not None:
                kwargs["json"] = json_payload
            response = method_fn(url, **kwargs)

            if response.status_code >= 500:
                last_error = f"HTTP {response.status_code}: {_extract_error_message(response)}"
                if attempt < total_attempts and retry_backoff > 0:
                    time.sleep(retry_backoff)
                continue

            return response, None, attempt

        except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            if attempt < total_attempts and retry_backoff > 0:
                time.sleep(retry_backoff)
        except requests.exceptions.RequestException as exc:
            return None, f"{type(exc).__name__}: {exc}", attempt

    return None, last_error, total_attempts


def _build_sync_payload(
    academic_record: Mapping[str, Any],
    existing_lms_record: Mapping[str, Any] | None = None,
) -> dict[str, str]:
    """Tạo payload chỉ chứa các trường được phép đồng bộ sang LMS."""
    class_raw = academic_record.get("class_name")
    if class_raw is None and existing_lms_record is not None:
        class_raw = existing_lms_record.get("class_name")

    return {
        "full_name": _normalize_value(academic_record.get("full_name")),
        "email": _normalize_value(academic_record.get("email")),
        "class_name": _normalize_value(class_raw),
    }


def _find_changed_fields(
    academic_record: Mapping[str, Any],
    lms_record: Mapping[str, Any],
) -> dict[str, tuple[str, str]]:
    """So sánh 3 trường đồng bộ giữa Academic và LMS, trả về `{field: (old_val, new_val)}`."""
    changes: dict[str, tuple[str, str]] = {}
    for field in SYNC_FIELDS:
        if field == "class_name" and (
            field not in academic_record or academic_record.get(field) is None
        ):
            continue
        old_val = _normalize_value(lms_record.get(field))
        new_val = _normalize_value(academic_record.get(field))
        if old_val != new_val:
            changes[field] = (old_val, new_val)
    return changes


def run_sync(
    config: SyncConfig | None = None,
    http_client: HttpClientProtocol | None = None,
) -> SyncSummary:
    """Thực thi một lượt đồng bộ đầy đủ từ Academic sang LMS.

    Hàm không làm crash tiến trình khi gặp dữ liệu bẩn hoặc lỗi mạng/timeout từ LMS;
    mọi kết quả đều được ghi nhận vào tệp log và trả về qua `SyncSummary`.
    """
    _configure_console_encoding()

    cfg = config or load_config()
    client: HttpClientProtocol = http_client or requests

    now = datetime.now()
    run_id = generate_run_id(now)

    cfg.log_dir.mkdir(parents=True, exist_ok=True)
    log_path = cfg.log_dir / f"sync_{run_id}.log"
    summary = SyncSummary(run_id=run_id, log_file=log_path)

    log_lines: list[str] = []

    def emit(
        *,
        student_id: str,
        field: str,
        change: str,
        status: str,
        message: str,
    ) -> None:
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        line = format_log_line(
            timestamp=ts,
            run_id=run_id,
            student_id=student_id,
            field=field,
            change=change,
            status=status,
            message=message,
        )
        log_lines.append(line)
        print(line)

    # Bước 1: Lấy danh sách sinh viên từ hệ thống nguồn Academic.
    academic_url = f"{cfg.academic_base_url.rstrip('/')}/students"
    acad_resp, acad_err, acad_attempts = _request_with_retry(
        client.get,
        academic_url,
        timeout=cfg.request_timeout,
        max_retries=cfg.max_retries,
        retry_backoff=cfg.retry_backoff,
    )

    if acad_resp is None:
        summary.total = 1
        summary.failed = 1
        emit(
            student_id="SYSTEM",
            field="GET /students",
            change="- -> -",
            status=STATUS_FAILED,
            message=f"Khong the ket noi Academic ({academic_url}) sau {acad_attempts} lan thu: {acad_err}",
        )
        _finalize_log(log_path, log_lines, summary)
        return summary

    if acad_resp.status_code != 200:
        summary.total = 1
        summary.failed = 1
        emit(
            student_id="SYSTEM",
            field="GET /students",
            change="- -> -",
            status=STATUS_FAILED,
            message=f"Academic tra ve ma loi {acad_resp.status_code}: {_extract_error_message(acad_resp)}",
        )
        _finalize_log(log_path, log_lines, summary)
        return summary

    try:
        students = acad_resp.json()
    except ValueError as exc:
        summary.total = 1
        summary.failed = 1
        emit(
            student_id="SYSTEM",
            field="GET /students",
            change="- -> -",
            status=STATUS_FAILED,
            message=f"Phan hoi JSON tu Academic khong hop le: {exc}",
        )
        _finalize_log(log_path, log_lines, summary)
        return summary

    if not isinstance(students, list):
        summary.total = 1
        summary.failed = 1
        emit(
            student_id="SYSTEM",
            field="GET /students",
            change="- -> -",
            status=STATUS_FAILED,
            message="Academic GET /students khong tra ve danh sach JSON",
        )
        _finalize_log(log_path, log_lines, summary)
        return summary

    lms_base = cfg.lms_base_url.rstrip("/")

    # Bước 2: Duyệt từng bản ghi sinh viên và đồng bộ sang LMS.
    for record in students:
        summary.total += 1
        student_id = _extract_student_id(record)

        is_valid, errors = validate_student(record)
        if not is_valid:
            summary.rejected += 1
            invalid_fields = _extract_invalid_fields(errors)
            raw_preview = (
                _normalize_value(record.get(invalid_fields.split(",")[0]))
                if isinstance(record, Mapping)
                else "<INVALID>"
            )
            emit(
                student_id=student_id,
                field=invalid_fields,
                change=f"{raw_preview or '<EMPTY>'} -> N/A",
                status=STATUS_REJECTED,
                message="; ".join(errors),
            )
            continue

        # Sau validate_student, các trường bắt buộc đã bảo đảm hợp lệ.
        student_id = record["student_id"].strip()
        lms_student_url = f"{lms_base}/students/{student_id}"

        # Bước 2a: Kiểm tra sinh viên hiện có trên LMS.
        lms_get_resp, lms_get_err, lms_get_attempts = _request_with_retry(
            client.get,
            lms_student_url,
            timeout=cfg.request_timeout,
            max_retries=cfg.max_retries,
            retry_backoff=cfg.retry_backoff,
        )

        if lms_get_resp is None:
            summary.failed += 1
            emit(
                student_id=student_id,
                field="GET /students/<id>",
                change="- -> -",
                status=STATUS_FAILED,
                message=f"LMS loi ket noi/timeout sau {lms_get_attempts} lan thu: {lms_get_err}",
            )
            continue

        # Bước 2b: Chưa tồn tại trên LMS (404) -> Thêm mới qua POST /students.
        if lms_get_resp.status_code == 404:
            post_payload = {
                "student_id": student_id,
                **_build_sync_payload(record),
            }
            post_resp, post_err, post_attempts = _request_with_retry(
                client.post,
                f"{lms_base}/students",
                timeout=cfg.request_timeout,
                max_retries=cfg.max_retries,
                retry_backoff=cfg.retry_backoff,
                json_payload=post_payload,
            )

            if post_resp is None:
                summary.failed += 1
                emit(
                    student_id=student_id,
                    field="POST /students",
                    change=f"None -> {post_payload['email']}",
                    status=STATUS_FAILED,
                    message=f"Them moi LMS that bai sau {post_attempts} lan thu: {post_err}",
                )
                continue

            if post_resp.status_code in (200, 201):
                summary.success += 1
                emit(
                    student_id=student_id,
                    field="INSERT",
                    change=(
                        f"None -> (full_name={post_payload['full_name']}, "
                        f"email={post_payload['email']}, class_name={post_payload['class_name']})"
                    ),
                    status=STATUS_SUCCESS,
                    message="INSERT sinh vien moi thanh cong (POST /students)",
                )
            else:
                summary.failed += 1
                emit(
                    student_id=student_id,
                    field="POST /students",
                    change=f"None -> {post_payload['email']}",
                    status=STATUS_FAILED,
                    message=f"LMS POST tra ve HTTP {post_resp.status_code}: {_extract_error_message(post_resp)}",
                )
            continue

        if lms_get_resp.status_code != 200:
            summary.failed += 1
            emit(
                student_id=student_id,
                field="GET /students/<id>",
                change="- -> -",
                status=STATUS_FAILED,
                message=f"LMS GET tra ve HTTP {lms_get_resp.status_code}: {_extract_error_message(lms_get_resp)}",
            )
            continue

        try:
            lms_record = lms_get_resp.json()
        except ValueError as exc:
            summary.failed += 1
            emit(
                student_id=student_id,
                field="GET /students/<id>",
                change="- -> -",
                status=STATUS_FAILED,
                message=f"Phan hoi JSON tu LMS khong hop le: {exc}",
            )
            continue

        if not isinstance(lms_record, Mapping):
            summary.failed += 1
            emit(
                student_id=student_id,
                field="GET /students/<id>",
                change="- -> -",
                status=STATUS_FAILED,
                message="LMS GET /students/<id> khong tra ve JSON object hop le",
            )
            continue

        # Bước 2c: Đã tồn tại -> đối chiếu 3 trường đồng bộ.
        changes = _find_changed_fields(record, lms_record)
        if not changes:
            summary.skipped += 1
            emit(
                student_id=student_id,
                field="full_name,email,class_name",
                change="- -> -",
                status=STATUS_SKIPPED,
                message="no changes",
            )
            continue

        put_payload = _build_sync_payload(record, existing_lms_record=lms_record)
        put_resp, put_err, put_attempts = _request_with_retry(
            client.put,
            lms_student_url,
            timeout=cfg.request_timeout,
            max_retries=cfg.max_retries,
            retry_backoff=cfg.retry_backoff,
            json_payload=put_payload,
        )

        changed_summary = ", ".join(
            f"{fld}: {old_v} -> {new_v}" for fld, (old_v, new_v) in changes.items()
        )
        changed_field_names = ",".join(changes.keys())

        if put_resp is None:
            summary.failed += 1
            emit(
                student_id=student_id,
                field=changed_field_names,
                change=changed_summary,
                status=STATUS_FAILED,
                message=f"Cap nhat LMS that bai sau {put_attempts} lan thu: {put_err}",
            )
            continue

        if put_resp.status_code == 200:
            summary.success += 1
            for fld, (old_v, new_v) in changes.items():
                emit(
                    student_id=student_id,
                    field=fld,
                    change=f"{old_v} -> {new_v}",
                    status=STATUS_SUCCESS,
                    message=f"Cap nhat truong {fld} thanh cong (PUT /students/{student_id})",
                )
        else:
            summary.failed += 1
            emit(
                student_id=student_id,
                field=changed_field_names,
                change=changed_summary,
                status=STATUS_FAILED,
                message=f"LMS PUT tra ve HTTP {put_resp.status_code}: {_extract_error_message(put_resp)}",
            )

    _finalize_log(log_path, log_lines, summary)
    return summary


def _finalize_log(log_path: Path, log_lines: list[str], summary: SyncSummary) -> None:
    """In dòng tổng kết ra console và ghi toàn bộ nhật ký vào tệp log."""
    summary_text = summary.summary_line
    print("-" * len(summary_text))
    print(summary_text)

    content_lines = [*log_lines, "-" * len(summary_text), summary_text]
    log_path.write_text("\n".join(content_lines) + "\n", encoding="utf-8")


def main() -> int:
    """Điểm vào CLI cho dịch vụ đồng bộ."""
    summary = run_sync()
    # Nếu không kết nối được Academic ngay bước lấy danh sách, trả về mã thoát 1.
    if summary.total == 1 and summary.failed == 1 and (
        summary.success == 0 and summary.skipped == 0 and summary.rejected == 0
    ):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
