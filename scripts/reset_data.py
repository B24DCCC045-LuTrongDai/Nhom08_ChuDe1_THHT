"""Script đưa hai CSDL MySQL độc lập (`academic_db`, `lms_db`) về trạng thái khởi tạo từ `data/*.csv`.

Chức năng:
    1. Đọc cấu hình kết nối MySQL từ `.env` (`DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`,
       `ACADEMIC_DB`, `LMS_DB`).
    2. Kết nối độc lập tới từng database; tạo database và bảng nếu chưa tồn tại.
    3. Làm sạch dữ liệu bảng hiện có và nạp lại dữ liệu chuẩn từ `data/academic_seed.csv`
       và `data/lms_seed.csv`.
"""

from __future__ import annotations

import csv
import os
import sys
from dataclasses import dataclass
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
ACADEMIC_CSV = PROJECT_ROOT / "data" / "academic_seed.csv"
LMS_CSV = PROJECT_ROOT / "data" / "lms_seed.csv"

if ENV_FILE.exists():
    load_dotenv(dotenv_path=ENV_FILE, override=False)

ACADEMIC_TABLE_DDL = """
CREATE TABLE IF NOT EXISTS students (
    student_id VARCHAR(20) PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(100) NOT NULL,
    phone VARCHAR(20),
    class_name VARCHAR(50) NOT NULL,
    updated_at DATETIME NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
"""

LMS_TABLE_DDL = """
CREATE TABLE IF NOT EXISTS lms_users (
    student_id VARCHAR(20) PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(100) NOT NULL,
    class_name VARCHAR(50) NOT NULL,
    last_login DATETIME NULL,
    course_count INT NOT NULL DEFAULT 0
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
"""


@dataclass(frozen=True)
class DbSettings:
    """Thông số kết nối MySQL đọc từ biến môi trường."""

    host: str
    port: int
    user: str
    password: str
    academic_db: str
    lms_db: str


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


def _validate_identifier(name: str) -> str:
    """Kiểm tra tên database chỉ chứa ký tự an toàn trước khi nội suy vào CREATE DATABASE."""
    if not name or not all(ch.isalnum() or ch == "_" for ch in name):
        raise ValueError(f"Ten database khong hop le: {name!r}")
    return name


def _connect_mysql(settings: DbSettings, database: str | None = None) -> pymysql.Connection[Any]:
    """Mở kết nối MySQL tới server hoặc một database cụ thể."""
    kwargs: dict[str, Any] = {
        "host": settings.host,
        "port": settings.port,
        "user": settings.user,
        "password": settings.password,
        "charset": "utf8mb4",
        "cursorclass": DictCursor,
    }
    if database is not None:
        kwargs["database"] = database
    return pymysql.connect(**kwargs)


def _read_academic_csv(csv_path: Path) -> list[tuple[str, str, str, str | None, str, str]]:
    """Đọc dữ liệu mẫu Academic từ tệp CSV."""
    if not csv_path.exists():
        raise FileNotFoundError(f"Khong tim thay tep du lieu Academic: {csv_path}")

    with csv_path.open(mode="r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        rows: list[tuple[str, str, str, str | None, str, str]] = []
        for row in reader:
            rows.append(
                (
                    row["student_id"].strip(),
                    row["full_name"].strip(),
                    row["email"].strip(),
                    row["phone"].strip() if row.get("phone") else None,
                    row["class_name"].strip(),
                    row["updated_at"].strip(),
                )
            )
    return rows


def _read_lms_csv(csv_path: Path) -> list[tuple[str, str, str, str, str | None, int]]:
    """Đọc dữ liệu mẫu LMS từ tệp CSV."""
    if not csv_path.exists():
        raise FileNotFoundError(f"Khong tim thay tep du lieu LMS: {csv_path}")

    with csv_path.open(mode="r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        rows: list[tuple[str, str, str, str, str | None, int]] = []
        for row in reader:
            last_login_raw = (row.get("last_login") or "").strip()
            course_raw = (row.get("course_count") or "0").strip()
            rows.append(
                (
                    row["student_id"].strip(),
                    row["full_name"].strip(),
                    row["email"].strip(),
                    row["class_name"].strip(),
                    last_login_raw if last_login_raw else None,
                    int(course_raw),
                )
            )
    return rows


def _ensure_databases(settings: DbSettings) -> None:
    """Tạo hai database độc lập nếu chưa tồn tại trên MySQL Server."""
    acad_db = _validate_identifier(settings.academic_db)
    lms_db = _validate_identifier(settings.lms_db)

    conn = _connect_mysql(settings)
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{acad_db}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{lms_db}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
        conn.commit()
    finally:
        conn.close()


def _reset_academic_db(
    settings: DbSettings,
    rows: list[tuple[str, str, str, str | None, str, str]],
) -> int:
    """Làm sạch và nạp lại bảng `students` trong `academic_db`."""
    conn = _connect_mysql(settings, database=settings.academic_db)
    try:
        with conn.cursor() as cursor:
            cursor.execute(ACADEMIC_TABLE_DDL)
            cursor.execute("DELETE FROM students")
            if rows:
                cursor.executemany(
                    """
                    INSERT INTO students (student_id, full_name, email, phone, class_name, updated_at)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    rows,
                )
        conn.commit()
        return len(rows)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _reset_lms_db(
    settings: DbSettings,
    rows: list[tuple[str, str, str, str, str | None, int]],
) -> int:
    """Làm sạch và nạp lại bảng `lms_users` trong `lms_db`."""
    conn = _connect_mysql(settings, database=settings.lms_db)
    try:
        with conn.cursor() as cursor:
            cursor.execute(LMS_TABLE_DDL)
            cursor.execute("DELETE FROM lms_users")
            if rows:
                cursor.executemany(
                    """
                    INSERT INTO lms_users (student_id, full_name, email, class_name, last_login, course_count)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    rows,
                )
        conn.commit()
        return len(rows)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def reset_all_data(
    settings: DbSettings | None = None,
    academic_csv: Path = ACADEMIC_CSV,
    lms_csv: Path = LMS_CSV,
) -> tuple[int, int]:
    """Thực hiện reset cả hai database về dữ liệu seed chuẩn."""
    cfg = settings or load_db_settings()
    academic_rows = _read_academic_csv(academic_csv)
    lms_rows = _read_lms_csv(lms_csv)

    _ensure_databases(cfg)
    acad_count = _reset_academic_db(cfg, academic_rows)
    lms_count = _reset_lms_db(cfg, lms_rows)
    return acad_count, lms_count


def main() -> int:
    """Điểm vào CLI cho `scripts/reset_data.py`."""
    _configure_console_encoding()
    try:
        cfg = load_db_settings()
        acad_count, lms_count = reset_all_data(cfg)
        print(
            f"[RESET OK] {cfg.academic_db}.students = {acad_count} ban ghi | "
            f"{cfg.lms_db}.lms_users = {lms_count} ban ghi."
        )
        return 0
    except (FileNotFoundError, ValueError, KeyError, pymysql.MySQLError) as exc:
        print(f"[RESET ERROR] Khong the khoi phuc du lieu MySQL: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
