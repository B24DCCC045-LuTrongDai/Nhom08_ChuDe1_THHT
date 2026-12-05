"""Kiểm tra tính hợp lệ của dữ liệu sinh viên trước khi đồng bộ sang LMS."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

# Regex kiểm tra email chuẩn thực dụng: local-part hợp lệ, có @, tên miền >= 2 nhãn.
EMAIL_PATTERN = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$"
)


def is_valid_email(email: Any) -> bool:
    """Kiểm tra `email` có phải chuỗi đúng định dạng email chuẩn hay không."""
    if not isinstance(email, str):
        return False

    cleaned = email.strip()
    if not cleaned or len(cleaned) > 254:
        return False

    if not EMAIL_PATTERN.match(cleaned):
        return False

    local_part, _, _ = cleaned.partition("@")
    if len(local_part) > 64:
        return False
    if local_part.startswith(".") or local_part.endswith(".") or ".." in local_part:
        return False

    return True


def validate_student(record: Any) -> tuple[bool, list[str]]:
    """Kiểm tra bản ghi sinh viên theo các quy tắc chuẩn của hệ thống.

    Quy tắc bắt buộc:
        - `student_id`: tồn tại, kiểu `str`, sau `.strip()` không rỗng.
        - `full_name`: tồn tại, kiểu `str`, sau `.strip()` không rỗng.
        - `email`: tồn tại, kiểu `str`, đúng định dạng email chuẩn.

    Returns:
        Tuple `(is_valid, errors)` trong đó `errors` là danh sách lý do vi phạm.
    """
    if not isinstance(record, Mapping):
        return False, ["Ban ghi sinh vien khong phai doi tuong dict hop le"]

    errors: list[str] = []

    student_id = record.get("student_id")
    if not isinstance(student_id, str) or not student_id.strip():
        errors.append("student_id bi thieu, khong phai chuoi hoac rong")

    full_name = record.get("full_name")
    if not isinstance(full_name, str) or not full_name.strip():
        errors.append("full_name bi thieu, khong phai chuoi hoac rong")

    email = record.get("email")
    if not isinstance(email, str) or not email.strip():
        errors.append("email bi thieu, khong phai chuoi hoac rong")
    elif not is_valid_email(email):
        errors.append(f"email '{email.strip()}' khong dung dinh dang chuan")

    return len(errors) == 0, errors
