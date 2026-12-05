"""Script truy vấn và hiển thị bảng đối chiếu cạnh nhau giữa `academic_db.students` và `lms_db.lms_users`.

Mỗi CSDL được truy vấn qua một kết nối độc lập, sau đó đối chiếu trong Python theo khóa liên kết
`student_id` trên 3 trường đồng bộ (`full_name`, `email`, `class_name`) và đánh dấu rõ các bản ghi
`MATCH`, `DIFF (...)`, `ONLY_ACADEMIC`, `ONLY_LMS`.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import pymysql
from pymysql.cursors import DictCursor

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    def load_dotenv(*args: object, **kwargs: object) -> bool:
        return False

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = PROJECT_ROOT / ".env"

if ENV_FILE.exists():
    load_dotenv(dotenv_path=ENV_FILE, override=False)

SYNC_FIELDS: tuple[str, ...] = ("full_name", "email", "class_name")


@dataclass(frozen=True)
class DbSettings:
    """Thông số kết nối MySQL đọc từ `.env` và biến môi trường."""

    host: str
    port: int
    user: str
    password: str
    academic_db: str
    lms_db: str


@dataclass(frozen=True)
class ComparisonRow:
    """Một dòng đối chiếu dữ liệu giữa Academic và LMS cho một `student_id`."""

    student_id: str
    academic: dict[str, str] | None
    lms: dict[str, str] | None
    status: str
    diff_fields: tuple[str, ...]


def _configure_console_encoding() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except OSError:
                pass


def load_db_settings() -> DbSettings:
    """Đọc cấu hình kết nối MySQL từ `.env` và biến môi trường."""
    if ENV_FILE.exists():
        load_dotenv(dotenv_path=ENV_FILE, override=False)

    port_raw = os.getenv("DB_PORT", "3306").strip()
    try:
        port = int(port_raw)
    except ValueError:
        port = 3306

    return DbSettings(
        host=os.getenv("DB_HOST", "localhost").strip() or "localhost",
        port=port,
        user=os.getenv("DB_USER", "root").strip() or "root",
        password=os.getenv("DB_PASSWORD", ""),
        academic_db=os.getenv("ACADEMIC_DB", "academic_db").strip() or "academic_db",
        lms_db=os.getenv("LMS_DB", "lms_db").strip() or "lms_db",
    )


def _format_cell_value(value: Any) -> str:
    """Chuẩn hóa giá trị cột MySQL sang chuỗi hiển thị an toàn."""
    if value is None:
        return "-"
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    text = str(value).strip()
    return text if text else "-"


def _normalize_row(row: Mapping[str, Any]) -> dict[str, str]:
    return {key: _format_cell_value(val) for key, val in row.items()}


def compare_records(
    academic_rows: Sequence[Mapping[str, Any]],
    lms_rows: Sequence[Mapping[str, Any]],
) -> list[ComparisonRow]:
    """Đối chiếu danh sách bản ghi từ Academic và LMS theo `student_id`."""
    acad_map: dict[str, dict[str, str]] = {}
    for row in academic_rows:
        sid = str(row.get("student_id", "")).strip()
        if sid:
            acad_map[sid] = _normalize_row(row)

    lms_map: dict[str, dict[str, str]] = {}
    for row in lms_rows:
        sid = str(row.get("student_id", "")).strip()
        if sid:
            lms_map[sid] = _normalize_row(row)

    all_ids = sorted(set(acad_map.keys()) | set(lms_map.keys()))
    result: list[ComparisonRow] = []

    for sid in all_ids:
        acad = acad_map.get(sid)
        lms = lms_map.get(sid)

        if acad is not None and lms is None:
            result.append(
                ComparisonRow(
                    student_id=sid,
                    academic=acad,
                    lms=None,
                    status="ONLY_ACADEMIC",
                    diff_fields=(),
                )
            )
        elif acad is None and lms is not None:
            result.append(
                ComparisonRow(
                    student_id=sid,
                    academic=None,
                    lms=lms,
                    status="ONLY_LMS",
                    diff_fields=(),
                )
            )
        else:
            assert acad is not None and lms is not None
            diffs = tuple(
                field
                for field in SYNC_FIELDS
                if acad.get(field, "-") != lms.get(field, "-")
            )
            status = f"DIFF ({', '.join(diffs)})" if diffs else "MATCH"
            result.append(
                ComparisonRow(
                    student_id=sid,
                    academic=acad,
                    lms=lms,
                    status=status,
                    diff_fields=diffs,
                )
            )

    return result


def _fetch_academic_rows(settings: DbSettings) -> list[dict[str, Any]]:
    conn = pymysql.connect(
        host=settings.host,
        port=settings.port,
        user=settings.user,
        password=settings.password,
        database=settings.academic_db,
        charset="utf8mb4",
        cursorclass=DictCursor,
    )
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT student_id, full_name, email, phone, class_name, updated_at "
                "FROM students ORDER BY student_id"
            )
            return list(cursor.fetchall())
    finally:
        conn.close()


def _fetch_lms_rows(settings: DbSettings) -> list[dict[str, Any]]:
    conn = pymysql.connect(
        host=settings.host,
        port=settings.port,
        user=settings.user,
        password=settings.password,
        database=settings.lms_db,
        charset="utf8mb4",
        cursorclass=DictCursor,
    )
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT student_id, full_name, email, class_name, last_login, course_count "
                "FROM lms_users ORDER BY student_id"
            )
            return list(cursor.fetchall())
    finally:
        conn.close()


def render_comparison_table(rows: Sequence[ComparisonRow]) -> str:
    """Tạo chuỗi bảng đối chiếu cạnh nhau rõ ràng để in lên màn hình terminal."""
    headers = [
        "student_id",
        "Acad Name",
        "Acad Email",
        "Acad Class",
        "LMS Name",
        "LMS Email",
        "LMS Class",
        "Courses",
        "Last Login",
        "Trang thai",
    ]

    table_data: list[list[str]] = []
    for item in rows:
        acad = item.academic or {}
        lms = item.lms or {}
        table_data.append(
            [
                item.student_id,
                acad.get("full_name", "-"),
                acad.get("email", "-"),
                acad.get("class_name", "-"),
                lms.get("full_name", "-"),
                lms.get("email", "-"),
                lms.get("class_name", "-"),
                lms.get("course_count", "-"),
                lms.get("last_login", "-"),
                item.status,
            ]
        )

    widths = [len(h) for h in headers]
    for row_vals in table_data:
        for idx, val in enumerate(row_vals):
            widths[idx] = max(widths[idx], len(val))

    def format_row(vals: Sequence[str]) -> str:
        return " | ".join(val.ljust(widths[idx]) for idx, val in enumerate(vals))

    separator = "-+-".join("-" * w for w in widths)
    lines = [
        "=== DOI CHIEU TRANG THAI DU LIEU: academic_db.students <-> lms_db.lms_users ===",
        format_row(headers),
        separator,
    ]
    for row_vals in table_data:
        lines.append(format_row(row_vals))

    match_count = sum(1 for r in rows if r.status == "MATCH")
    diff_count = sum(1 for r in rows if r.status.startswith("DIFF"))
    only_acad_count = sum(1 for r in rows if r.status == "ONLY_ACADEMIC")
    only_lms_count = sum(1 for r in rows if r.status == "ONLY_LMS")

    lines.append(separator)
    lines.append(
        f"TONG KET: TOTAL={len(rows)} | MATCH={match_count} | DIFF={diff_count} | "
        f"ONLY_ACADEMIC={only_acad_count} | ONLY_LMS={only_lms_count}"
    )

    mismatches = [r for r in rows if r.status != "MATCH"]
    if mismatches:
        lines.append("")
        lines.append("Chi tiet ban ghi lech / chua dong bo:")
        for r in mismatches:
            if r.status == "ONLY_ACADEMIC":
                acad = r.academic or {}
                lines.append(
                    f"  - {r.student_id} [ONLY_ACADEMIC]: "
                    f"full_name={acad.get('full_name')}, email={acad.get('email')}, "
                    f"class_name={acad.get('class_name')} (chua co tren LMS)"
                )
            elif r.status == "ONLY_LMS":
                lms = r.lms or {}
                lines.append(
                    f"  - {r.student_id} [ONLY_LMS]: "
                    f"email={lms.get('email')} (khong ton tai trong Academic)"
                )
            else:
                acad = r.academic or {}
                lms = r.lms or {}
                field_details = ", ".join(
                    f"{f}: LMS='{lms.get(f)}' vs Academic='{acad.get(f)}'"
                    for f in r.diff_fields
                )
                lines.append(f"  - {r.student_id} [{r.status}]: {field_details}")

    return "\n".join(lines)


def main() -> int:
    """Điểm vào CLI cho `scripts/show_state.py`."""
    _configure_console_encoding()
    try:
        settings = load_db_settings()
        academic_rows = _fetch_academic_rows(settings)
        lms_rows = _fetch_lms_rows(settings)
        comparison = compare_records(academic_rows, lms_rows)
        print(render_comparison_table(comparison))
        return 0
    except pymysql.MySQLError as exc:
        print(f"[SHOW_STATE ERROR] Loi truy van MySQL: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
