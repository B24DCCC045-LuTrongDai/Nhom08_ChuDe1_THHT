"""Bộ kiểm thử tự động cho dịch vụ đồng bộ Academic -> LMS (pytest)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest
import requests

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.show_state import compare_records
from sync_service import config as sync_config
from sync_service.config import SyncConfig, load_config
from sync_service.sync import run_sync
from sync_service.validators import is_valid_email, validate_student


class FakeResponse:
    """Giả lập tối giản đối tượng `requests.Response` phục vụ unit/integration test."""

    def __init__(
        self,
        status_code: int,
        json_data: Any = None,
        text: str = "",
    ) -> None:
        self.status_code = status_code
        self._json_data = json_data
        self.text = text if text else (json.dumps(json_data) if json_data is not None else "")

    def json(self) -> Any:
        if isinstance(self._json_data, Exception):
            raise self._json_data
        return self._json_data


class FakeHttpClient:
    """Client HTTP giả lập thay thế `requests` để theo dõi số lần gọi và payload gửi đi."""

    def __init__(self, handler: Any) -> None:
        self._handler = handler
        self.calls: list[dict[str, Any]] = []

    def _dispatch(self, method: str, url: str, **kwargs: Any) -> FakeResponse:
        call_info = {"method": method, "url": url, **kwargs}
        self.calls.append(call_info)
        return self._handler(method, url, kwargs, len(self.calls))

    def get(self, url: str, **kwargs: Any) -> FakeResponse:
        return self._dispatch("GET", url, **kwargs)

    def post(self, url: str, **kwargs: Any) -> FakeResponse:
        return self._dispatch("POST", url, **kwargs)

    def put(self, url: str, **kwargs: Any) -> FakeResponse:
        return self._dispatch("PUT", url, **kwargs)


def _make_config(tmp_path: Path, max_retries: int = 3) -> SyncConfig:
    return SyncConfig(
        academic_base_url="http://127.0.0.1:5001",
        lms_base_url="http://127.0.0.1:5002",
        request_timeout=2.0,
        max_retries=max_retries,
        retry_backoff=0.0,
        log_dir=tmp_path / "logs",
    )


# ---------------------------------------------------------------------------
# 1. Kiểm thử cấu hình (`sync_service/config.py`)
# ---------------------------------------------------------------------------

def test_load_config_reads_env_overrides(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ACADEMIC_PORT", "5101")
    monkeypatch.setenv("LMS_PORT", "5102")
    monkeypatch.setenv("REQUEST_TIMEOUT", "9.5")
    monkeypatch.setenv("MAX_RETRIES", "4")
    monkeypatch.setenv("RETRY_BACKOFF", "0.25")
    monkeypatch.setenv("LOG_DIR", str(tmp_path / "custom_logs"))
    for var in ("ACADEMIC_BASE_URL", "ACADEMIC_HOST", "LMS_BASE_URL", "LMS_HOST"):
        monkeypatch.delenv(var, raising=False)

    cfg = load_config()
    assert cfg.academic_base_url == "http://127.0.0.1:5101"
    assert cfg.lms_base_url == "http://127.0.0.1:5102"
    assert cfg.request_timeout == 9.5
    assert cfg.max_retries == 4
    assert cfg.retry_backoff == 0.25
    assert cfg.log_dir == tmp_path / "custom_logs"


def test_load_config_supports_direct_module_attr_override(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in (
        "ACADEMIC_BASE_URL",
        "ACADEMIC_HOST",
        "ACADEMIC_PORT",
        "LMS_BASE_URL",
        "LMS_HOST",
        "LMS_PORT",
        "MAX_RETRIES",
    ):
        monkeypatch.delenv(var, raising=False)

    monkeypatch.setattr(sync_config, "ACADEMIC_BASE_URL", "http://127.0.0.1:5999")
    monkeypatch.setattr(sync_config, "MAX_RETRIES", 5)

    cfg = load_config()
    assert cfg.academic_base_url == "http://127.0.0.1:5999"
    assert cfg.max_retries == 5


# ---------------------------------------------------------------------------
# 2. Kiểm thử validator (`sync_service/validators.py`)
# ---------------------------------------------------------------------------

def test_validate_student_valid_record() -> None:
    valid, errors = validate_student(
        {
            "student_id": "SV001",
            "full_name": "Nguyen Van An",
            "email": "an.nv@edu.vn",
            "class_name": "D24CQCN01",
        }
    )
    assert valid is True
    assert errors == []


@pytest.mark.parametrize(
    "bad_email",
    [
        "",
        "   ",
        "invalid-email",
        "an@",
        "@edu.vn",
        "an@domain",
        "an@domain.",
        "an@.edu.vn",
        "an@edu..vn",
        "an nv@edu.vn",
        ".an@edu.vn",
        "an.@edu.vn",
        "a..b@edu.vn",
        None,
        12345,
    ],
)
def test_is_valid_email_rejects_malformed_values(bad_email: Any) -> None:
    assert is_valid_email(bad_email) is False


@pytest.mark.parametrize(
    ("record", "expected_keyword"),
    [
        ({"student_id": "", "full_name": "A", "email": "a@edu.vn"}, "student_id"),
        ({"student_id": "   ", "full_name": "A", "email": "a@edu.vn"}, "student_id"),
        ({"full_name": "A", "email": "a@edu.vn"}, "student_id"),
        ({"student_id": "SV01", "full_name": "", "email": "a@edu.vn"}, "full_name"),
        ({"student_id": "SV01", "full_name": None, "email": "a@edu.vn"}, "full_name"),
        ({"student_id": "SV01", "full_name": "A", "email": "bad-email"}, "email"),
        ("not-a-dict", "dict"),
    ],
)
def test_validate_student_invalid_cases(record: Any, expected_keyword: str) -> None:
    valid, errors = validate_student(record)
    assert valid is False
    assert any(expected_keyword in err for err in errors)


# ---------------------------------------------------------------------------
# 3. Kiểm thử luồng đồng bộ: INSERT, UPDATE, SKIPPED, REJECTED, RETRY/FAILED
# ---------------------------------------------------------------------------

def test_sync_insert_new_student_via_post(tmp_path: Path) -> None:
    academic_students = [
        {
            "student_id": "SV012",
            "full_name": "Ly Thanh Thao",
            "email": "thao.lt@edu.vn",
            "phone": "0901000012",
            "class_name": "D24CQCN04",
            "updated_at": "2026-12-01 11:20:00",
        }
    ]

    def handler(method: str, url: str, kwargs: dict[str, Any], _idx: int) -> FakeResponse:
        if method == "GET" and url.endswith("/students"):
            return FakeResponse(200, academic_students)
        if method == "GET" and url.endswith("/students/SV012"):
            return FakeResponse(404, {"error": "Not found"})
        if method == "POST" and url.endswith("/students"):
            return FakeResponse(201, {**kwargs["json"], "last_login": None, "course_count": 0})
        raise AssertionError(f"Unexpected call: {method} {url}")

    client = FakeHttpClient(handler)
    summary = run_sync(config=_make_config(tmp_path), http_client=client)

    assert summary.total == 1
    assert summary.success == 1
    assert summary.failed == 0
    assert summary.skipped == 0
    assert summary.rejected == 0

    post_calls = [c for c in client.calls if c["method"] == "POST"]
    assert len(post_calls) == 1
    assert post_calls[0]["json"] == {
        "student_id": "SV012",
        "full_name": "Ly Thanh Thao",
        "email": "thao.lt@edu.vn",
        "class_name": "D24CQCN04",
    }

    assert summary.log_file is not None and summary.log_file.exists()
    log_text = summary.log_file.read_text(encoding="utf-8")
    assert "SV012" in log_text
    assert "INSERT" in log_text
    assert "SUCCESS" in log_text


def test_sync_update_single_student_preserves_learning_fields(tmp_path: Path) -> None:
    academic_students = [
        {
            "student_id": "SV002",
            "full_name": "Tran Thi Binh",
            "email": "binh.tt.new@edu.vn",
            "phone": "0901000002",
            "class_name": "D24CQCN01",
            "updated_at": "2026-12-01 09:15:00",
        }
    ]
    lms_existing = {
        "student_id": "SV002",
        "full_name": "Tran Thi Binh",
        "email": "binh.tt@edu.vn",
        "class_name": "D24CQCN01",
        "last_login": "2026-11-29 14:20:00",
        "course_count": 4,
    }

    def handler(method: str, url: str, kwargs: dict[str, Any], _idx: int) -> FakeResponse:
        if method == "GET" and url.endswith("/students"):
            return FakeResponse(200, academic_students)
        if method == "GET" and url.endswith("/students/SV002"):
            return FakeResponse(200, lms_existing)
        if method == "PUT" and url.endswith("/students/SV002"):
            return FakeResponse(200, {**lms_existing, **kwargs["json"]})
        raise AssertionError(f"Unexpected call: {method} {url}")

    client = FakeHttpClient(handler)
    summary = run_sync(config=_make_config(tmp_path), http_client=client)

    assert summary.total == 1
    assert summary.success == 1
    assert summary.failed == 0

    put_calls = [c for c in client.calls if c["method"] == "PUT"]
    assert len(put_calls) == 1
    sent_payload = put_calls[0]["json"]
    assert sent_payload == {
        "full_name": "Tran Thi Binh",
        "email": "binh.tt.new@edu.vn",
        "class_name": "D24CQCN01",
    }
    assert "last_login" not in sent_payload
    assert "course_count" not in sent_payload
    assert "phone" not in sent_payload
    assert "updated_at" not in sent_payload

    log_text = summary.log_file.read_text(encoding="utf-8")
    assert "binh.tt@edu.vn -> binh.tt.new@edu.vn" in log_text
    assert "| email |" in log_text
    assert "| SUCCESS |" in log_text


def test_sync_second_run_all_skipped_without_put(tmp_path: Path) -> None:
    academic_students = [
        {
            "student_id": "SV001",
            "full_name": "Nguyen Van An",
            "email": "an.nv@edu.vn",
            "phone": "0901000001",
            "class_name": "D24CQCN01",
        },
        {
            "student_id": "SV003",
            "full_name": "Le Hoang Cuong",
            "email": "cuong.lh@edu.vn",
            "phone": "0901000003",
            "class_name": "D24CQCN01",
        },
    ]
    lms_db = {
        "SV001": {
            "student_id": "SV001",
            "full_name": "Nguyen Van An",
            "email": "an.nv@edu.vn",
            "class_name": "D24CQCN01",
            "last_login": "2026-11-30 20:10:00",
            "course_count": 5,
        },
        "SV003": {
            "student_id": "SV003",
            "full_name": "Le Hoang Cuong",
            "email": "cuong.lh@edu.vn",
            "class_name": "D24CQCN01",
            "last_login": "2026-11-30 19:05:00",
            "course_count": 6,
        },
    }

    def handler(method: str, url: str, _kwargs: dict[str, Any], _idx: int) -> FakeResponse:
        if method == "GET" and url.endswith("/students"):
            return FakeResponse(200, academic_students)
        if method == "GET":
            sid = url.rsplit("/", 1)[-1]
            return FakeResponse(200, lms_db[sid])
        raise AssertionError(f"Khong duoc phep goi {method} khi du lieu khong doi")

    client = FakeHttpClient(handler)
    summary = run_sync(config=_make_config(tmp_path), http_client=client)

    assert summary.total == 2
    assert summary.skipped == 2
    assert summary.success == 0
    assert summary.failed == 0
    assert summary.rejected == 0
    assert all(c["method"] == "GET" for c in client.calls)

    log_text = summary.log_file.read_text(encoding="utf-8")
    assert "SKIPPED" in log_text
    assert "no changes" in log_text
    assert f"run_id={summary.run_id}" in log_text


def test_sync_seed_12_students_mixed_outcomes(tmp_path: Path) -> None:
    """Mô phỏng Kịch bản 2 với đúng 12 sinh viên mẫu (8 khớp, 3 lệch email, 1 mới)."""
    academic_students = [
        {"student_id": f"SV{i:03d}", "full_name": f"Sinh Vien {i}", "email": f"sv{i}@edu.vn", "class_name": "D24CQCN01"}
        for i in range(1, 13)
    ]
    academic_students[1]["email"] = "sv2.new@edu.vn"
    academic_students[4]["email"] = "sv5.new@edu.vn"
    academic_students[8]["email"] = "sv9.new@edu.vn"

    lms_db = {
        f"SV{i:03d}": {
            "student_id": f"SV{i:03d}",
            "full_name": f"Sinh Vien {i}",
            "email": f"sv{i}@edu.vn",
            "class_name": "D24CQCN01",
            "last_login": "2026-11-30 10:00:00",
            "course_count": i,
        }
        for i in range(1, 12)
    }

    def handler(method: str, url: str, kwargs: dict[str, Any], _idx: int) -> FakeResponse:
        if method == "GET" and url.endswith("/students"):
            return FakeResponse(200, academic_students)
        if method == "GET":
            sid = url.rsplit("/", 1)[-1]
            if sid not in lms_db:
                return FakeResponse(404, {"error": "Not found"})
            return FakeResponse(200, lms_db[sid])
        if method == "PUT":
            sid = url.rsplit("/", 1)[-1]
            lms_db[sid].update(kwargs["json"])
            return FakeResponse(200, lms_db[sid])
        if method == "POST":
            payload = kwargs["json"]
            lms_db[payload["student_id"]] = {**payload, "last_login": None, "course_count": 0}
            return FakeResponse(201, lms_db[payload["student_id"]])
        raise AssertionError(f"Unexpected: {method} {url}")

    client = FakeHttpClient(handler)
    summary = run_sync(config=_make_config(tmp_path), http_client=client)

    assert summary.total == 12
    assert summary.success == 4
    assert summary.skipped == 8
    assert summary.failed == 0
    assert summary.rejected == 0
    assert len([c for c in client.calls if c["method"] == "PUT"]) == 3
    assert len([c for c in client.calls if c["method"] == "POST"]) == 1

    # Chạy lại lần 2 liên tiếp (Kịch bản 5) -> toàn bộ 12 bản ghi SKIPPED
    client_second = FakeHttpClient(handler)
    summary_second = run_sync(config=_make_config(tmp_path), http_client=client_second)
    assert summary_second.total == 12
    assert summary_second.skipped == 12
    assert summary_second.success == 0
    assert len([c for c in client_second.calls if c["method"] in ("PUT", "POST")]) == 0


def test_sync_rejects_invalid_records_and_continues_valid_ones(tmp_path: Path) -> None:
    academic_students = [
        {"student_id": "", "full_name": "Thieu ID", "email": "noid@edu.vn", "class_name": "D24CQCN01"},
        {"student_id": "SV090", "full_name": "   ", "email": "noname@edu.vn", "class_name": "D24CQCN01"},
        {"student_id": "SV091", "full_name": "Sai Email", "email": "not-an-email", "class_name": "D24CQCN01"},
        {"student_id": "SV001", "full_name": "Nguyen Van An", "email": "an.new@edu.vn", "class_name": "D24CQCN01"},
    ]
    lms_sv001 = {
        "student_id": "SV001",
        "full_name": "Nguyen Van An",
        "email": "an.nv@edu.vn",
        "class_name": "D24CQCN01",
        "last_login": "2026-11-30 20:10:00",
        "course_count": 5,
    }

    def handler(method: str, url: str, kwargs: dict[str, Any], _idx: int) -> FakeResponse:
        if method == "GET" and url.endswith("/students"):
            return FakeResponse(200, academic_students)
        if method == "GET" and url.endswith("/students/SV001"):
            return FakeResponse(200, lms_sv001)
        if method == "PUT" and url.endswith("/students/SV001"):
            return FakeResponse(200, {**lms_sv001, **kwargs["json"]})
        raise AssertionError(f"Khong duoc goi LMS cho ban ghi bi REJECTED: {method} {url}")

    client = FakeHttpClient(handler)
    summary = run_sync(config=_make_config(tmp_path), http_client=client)

    assert summary.total == 4
    assert summary.rejected == 3
    assert summary.success == 1
    assert summary.failed == 0
    assert summary.skipped == 0

    log_text = summary.log_file.read_text(encoding="utf-8")
    assert log_text.count("| REJECTED |") == 3
    assert "| SV001 | email | an.nv@edu.vn -> an.new@edu.vn | SUCCESS |" in log_text


def test_sync_lms_connection_error_retries_3_times_and_recovers(tmp_path: Path) -> None:
    academic_students = [
        {"student_id": "SV002", "full_name": "Tran Thi Binh", "email": "binh.new@edu.vn", "class_name": "D24CQCN01"},
        {"student_id": "SV012", "full_name": "Ly Thanh Thao", "email": "thao.lt@edu.vn", "class_name": "D24CQCN04"},
    ]

    # Lần 1: LMS tắt hoàn toàn -> ConnectionError
    def down_handler(method: str, url: str, _kwargs: dict[str, Any], _idx: int) -> FakeResponse:
        if method == "GET" and url.endswith("/students"):
            return FakeResponse(200, academic_students)
        raise requests.exceptions.ConnectionError("LMS connection refused")

    down_client = FakeHttpClient(down_handler)
    summary_down = run_sync(config=_make_config(tmp_path, max_retries=3), http_client=down_client)

    assert summary_down.total == 2
    assert summary_down.failed == 2
    assert summary_down.success == 0
    # 1 lần GET /students (Academic) + 3 lần retry GET /students/SV002 + 3 lần retry GET /students/SV012
    sv002_attempts = [c for c in down_client.calls if c["url"].endswith("/students/SV002")]
    sv012_attempts = [c for c in down_client.calls if c["url"].endswith("/students/SV012")]
    assert len(sv002_attempts) == 3
    assert len(sv012_attempts) == 3

    log_down = summary_down.log_file.read_text(encoding="utf-8")
    assert log_down.count("| FAILED |") == 2
    assert "3 lan thu" in log_down

    # Lần 2: Bật lại LMS -> đồng bộ bù thành công
    lms_sv002 = {
        "student_id": "SV002",
        "full_name": "Tran Thi Binh",
        "email": "binh.tt@edu.vn",
        "class_name": "D24CQCN01",
    }

    def up_handler(method: str, url: str, kwargs: dict[str, Any], _idx: int) -> FakeResponse:
        if method == "GET" and url.endswith("/students"):
            return FakeResponse(200, academic_students)
        if method == "GET" and url.endswith("/students/SV002"):
            return FakeResponse(200, lms_sv002)
        if method == "GET" and url.endswith("/students/SV012"):
            return FakeResponse(404, {"error": "Not found"})
        if method == "PUT" and url.endswith("/students/SV002"):
            return FakeResponse(200, {**lms_sv002, **kwargs["json"]})
        if method == "POST" and url.endswith("/students"):
            return FakeResponse(201, kwargs["json"])
        raise AssertionError(f"Unexpected: {method} {url}")

    up_client = FakeHttpClient(up_handler)
    summary_up = run_sync(config=_make_config(tmp_path, max_retries=3), http_client=up_client)

    assert summary_up.total == 2
    assert summary_up.success == 2
    assert summary_up.failed == 0


def test_sync_lms_timeout_retries_and_transient_recovery(tmp_path: Path) -> None:
    academic_students = [
        {"student_id": "SV005", "full_name": "Hoang Quoc Dat", "email": "dat.hq2026@edu.vn", "class_name": "D24CQCN02"},
        {"student_id": "SV006", "full_name": "Vu Thu Ha", "email": "ha.vt@edu.vn", "class_name": "D24CQCN02"},
    ]
    put_attempts_sv005 = 0

    def handler(method: str, url: str, kwargs: dict[str, Any], _idx: int) -> FakeResponse:
        nonlocal put_attempts_sv005
        if method == "GET" and url.endswith("/students"):
            return FakeResponse(200, academic_students)
        if method == "GET" and url.endswith("/students/SV005"):
            return FakeResponse(
                200,
                {
                    "student_id": "SV005",
                    "full_name": "Hoang Quoc Dat",
                    "email": "dat.hq@edu.vn",
                    "class_name": "D24CQCN02",
                },
            )
        if method == "PUT" and url.endswith("/students/SV005"):
            put_attempts_sv005 += 1
            if put_attempts_sv005 < 3:
                raise requests.exceptions.Timeout("Read timed out")
            return FakeResponse(200, kwargs["json"])
        if method == "GET" and url.endswith("/students/SV006"):
            raise requests.exceptions.Timeout("LMS timeout")
        raise AssertionError(f"Unexpected: {method} {url}")

    client = FakeHttpClient(handler)
    summary = run_sync(config=_make_config(tmp_path, max_retries=3), http_client=client)

    # SV005 thử 3 lần (2 lần timeout, lần 3 thành công) -> SUCCESS; SV006 timeout cả 3 lần -> FAILED
    assert put_attempts_sv005 == 3
    assert summary.total == 2
    assert summary.success == 1
    assert summary.failed == 1


def test_sync_academic_unavailable_does_not_crash(tmp_path: Path) -> None:
    def handler(method: str, url: str, _kwargs: dict[str, Any], _idx: int) -> FakeResponse:
        raise requests.exceptions.ConnectionError("Academic down")

    client = FakeHttpClient(handler)
    summary = run_sync(config=_make_config(tmp_path, max_retries=3), http_client=client)

    assert summary.total == 1
    assert summary.failed == 1
    assert len(client.calls) == 3
    log_text = summary.log_file.read_text(encoding="utf-8")
    assert "| SYSTEM | GET /students |" in log_text
    assert "| FAILED |" in log_text


def test_sync_lms_500_retries_but_400_fails_immediately(tmp_path: Path) -> None:
    academic_students = [
        {"student_id": "SV001", "full_name": "Nguyen Van An", "email": "an@edu.vn", "class_name": "D24CQCN01"},
        {"student_id": "SV002", "full_name": "Tran Thi Binh", "email": "binh@edu.vn", "class_name": ""},
    ]

    def handler(method: str, url: str, _kwargs: dict[str, Any], _idx: int) -> FakeResponse:
        if method == "GET" and url.endswith("/students"):
            return FakeResponse(200, academic_students)
        if method == "GET" and url.endswith("/students/SV001"):
            return FakeResponse(500, {"error": "Simulated 500"})
        if method == "GET" and url.endswith("/students/SV002"):
            return FakeResponse(404, {"error": "Not found"})
        if method == "POST" and url.endswith("/students"):
            return FakeResponse(400, {"error": "Thieu class_name"})
        raise AssertionError(f"Unexpected: {method} {url}")

    client = FakeHttpClient(handler)
    summary = run_sync(config=_make_config(tmp_path, max_retries=3), http_client=client)

    assert summary.total == 2
    assert summary.failed == 2
    # HTTP 500 được retry đủ 3 lần; HTTP 400 dừng ngay sau 1 lần gọi POST
    assert len([c for c in client.calls if c["url"].endswith("/students/SV001")]) == 3
    assert len([c for c in client.calls if c["method"] == "POST"]) == 1


# ---------------------------------------------------------------------------
# 4. Kiểm thử logic đối chiếu trong `scripts/show_state.py`
# ---------------------------------------------------------------------------

def test_show_state_compare_records() -> None:
    acad = [
        {"student_id": "SV001", "full_name": "An", "email": "an@edu.vn", "class_name": "C1"},
        {"student_id": "SV002", "full_name": "Binh", "email": "binh.new@edu.vn", "class_name": "C1"},
        {"student_id": "SV012", "full_name": "Thao", "email": "thao@edu.vn", "class_name": "C4"},
    ]
    lms = [
        {"student_id": "SV001", "full_name": "An", "email": "an@edu.vn", "class_name": "C1", "course_count": 5},
        {"student_id": "SV002", "full_name": "Binh", "email": "binh@edu.vn", "class_name": "C1", "course_count": 4},
        {"student_id": "SV999", "full_name": "Cu", "email": "cu@edu.vn", "class_name": "C9", "course_count": 1},
    ]

    rows = compare_records(acad, lms)
    status_by_id = {r.student_id: r.status for r in rows}

    assert status_by_id["SV001"] == "MATCH"
    assert status_by_id["SV002"] == "DIFF (email)"
    assert status_by_id["SV012"] == "ONLY_ACADEMIC"
    assert status_by_id["SV999"] == "ONLY_LMS"
