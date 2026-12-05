"""Cấu hình cho dịch vụ đồng bộ Academic -> LMS.

Đọc tham số từ biến môi trường và tệp `.env` ở thư mục gốc dự án để có thể
thay đổi cổng dịch vụ, timeout, số lần retry hoặc thư mục log mà không
cần chỉnh sửa mã nguồn trong `sync.py`.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - fallback khi chưa cài python-dotenv
    def load_dotenv(*args: object, **kwargs: object) -> bool:
        return False


PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = PROJECT_ROOT / ".env"

# Nạp .env nếu tồn tại; giữ nguyên biến môi trường đã đặt từ shell hoặc test.
if ENV_FILE.exists():
    load_dotenv(dotenv_path=ENV_FILE, override=False)

DEFAULT_ACADEMIC_HOST = "127.0.0.1"
DEFAULT_ACADEMIC_PORT = 5001
DEFAULT_LMS_HOST = "127.0.0.1"
DEFAULT_LMS_PORT = 5002
DEFAULT_REQUEST_TIMEOUT = 5.0
DEFAULT_MAX_RETRIES = 3
DEFAULT_RETRY_BACKOFF = 0.5
DEFAULT_LOG_DIR = Path(__file__).resolve().parent / "logs"


def _parse_int(value: str | None, default: int, minimum: int = 1) -> int:
    """Chuyển đổi chuỗi sang số nguyên hợp lệ, bảo đảm >= minimum."""
    if value is None or not value.strip():
        return default
    try:
        parsed = int(value.strip())
    except ValueError:
        return default
    return max(parsed, minimum)


def _parse_float(value: str | None, default: float, minimum: float = 0.0) -> float:
    """Chuyển đổi chuỗi sang số thực hợp lệ, bảo đảm >= minimum."""
    if value is None or not value.strip():
        return default
    try:
        parsed = float(value.strip())
    except ValueError:
        return default
    return max(parsed, minimum)


def _resolve_base_url(
    url_env: str,
    host_env: str,
    port_env: str,
    default_host: str,
    default_port: int,
    fallback_url: str | None = None,
) -> str:
    """Xác định base URL từ biến URL đầy đủ hoặc ghép từ host và port."""
    explicit_url = os.getenv(url_env)
    if explicit_url and explicit_url.strip():
        return explicit_url.strip().rstrip("/")

    env_host = os.getenv(host_env)
    env_port = os.getenv(port_env)
    if (env_host and env_host.strip()) or (env_port and env_port.strip()):
        host = env_host.strip() if env_host and env_host.strip() else default_host
        port = _parse_int(env_port, default_port, minimum=1)
        return f"http://{host}:{port}"

    if fallback_url is not None:
        return fallback_url.strip().rstrip("/")
    return f"http://{default_host}:{default_port}"


def _resolve_log_dir(fallback_dir: Path | None = None) -> Path:
    """Xác định thư mục lưu tệp log (tuyệt đối hóa theo PROJECT_ROOT nếu là đường dẫn tương đối)."""
    env_log_dir = os.getenv("LOG_DIR")
    if env_log_dir and env_log_dir.strip():
        candidate = Path(env_log_dir.strip())
        return candidate if candidate.is_absolute() else (PROJECT_ROOT / candidate)
    return fallback_dir if fallback_dir is not None else DEFAULT_LOG_DIR


# Các hằng cấu hình mặc định cấp module (có thể chỉnh trực tiếp hoặc qua .env)
ACADEMIC_BASE_URL: str = _resolve_base_url(
    "ACADEMIC_BASE_URL",
    "ACADEMIC_HOST",
    "ACADEMIC_PORT",
    DEFAULT_ACADEMIC_HOST,
    DEFAULT_ACADEMIC_PORT,
)
LMS_BASE_URL: str = _resolve_base_url(
    "LMS_BASE_URL",
    "LMS_HOST",
    "LMS_PORT",
    DEFAULT_LMS_HOST,
    DEFAULT_LMS_PORT,
)
REQUEST_TIMEOUT: float = _parse_float(
    os.getenv("REQUEST_TIMEOUT"),
    DEFAULT_REQUEST_TIMEOUT,
    minimum=0.1,
)
MAX_RETRIES: int = _parse_int(
    os.getenv("MAX_RETRIES"),
    DEFAULT_MAX_RETRIES,
    minimum=1,
)
RETRY_BACKOFF: float = _parse_float(
    os.getenv("RETRY_BACKOFF") or os.getenv("RETRY_DELAY"),
    DEFAULT_RETRY_BACKOFF,
    minimum=0.0,
)
LOG_DIR: Path = _resolve_log_dir(DEFAULT_LOG_DIR)


@dataclass(frozen=True)
class SyncConfig:
    """Đối tượng chứa toàn bộ tham số cấu hình cho một lượt chạy đồng bộ."""

    academic_base_url: str = ACADEMIC_BASE_URL
    lms_base_url: str = LMS_BASE_URL
    request_timeout: float = REQUEST_TIMEOUT
    max_retries: int = MAX_RETRIES
    retry_backoff: float = RETRY_BACKOFF
    log_dir: Path = LOG_DIR


def load_config(
    *,
    reload_dotenv: bool = False,
    env_file: Path | None = None,
) -> SyncConfig:
    """Đọc cấu hình mới nhất từ biến môi trường và giá trị mặc định trong `config.py`.

    `.env` đã được nạp tự động lúc import module. Chỉ nạp lại từ tệp khi
    `reload_dotenv=True` hoặc truyền `env_file` tường minh để tránh ghi đè
    các biến môi trường đã được xóa/cô lập trong kiểm thử.
    """
    target_env = env_file if env_file is not None else ENV_FILE
    if (reload_dotenv or env_file is not None) and target_env.exists():
        load_dotenv(dotenv_path=target_env, override=False)

    academic_url = _resolve_base_url(
        "ACADEMIC_BASE_URL",
        "ACADEMIC_HOST",
        "ACADEMIC_PORT",
        DEFAULT_ACADEMIC_HOST,
        DEFAULT_ACADEMIC_PORT,
        fallback_url=ACADEMIC_BASE_URL,
    )
    lms_url = _resolve_base_url(
        "LMS_BASE_URL",
        "LMS_HOST",
        "LMS_PORT",
        DEFAULT_LMS_HOST,
        DEFAULT_LMS_PORT,
        fallback_url=LMS_BASE_URL,
    )
    timeout = _parse_float(os.getenv("REQUEST_TIMEOUT"), REQUEST_TIMEOUT, minimum=0.1)
    max_retries = _parse_int(os.getenv("MAX_RETRIES"), MAX_RETRIES, minimum=1)
    retry_backoff = _parse_float(
        os.getenv("RETRY_BACKOFF") or os.getenv("RETRY_DELAY"),
        RETRY_BACKOFF,
        minimum=0.0,
    )
    log_dir = _resolve_log_dir(LOG_DIR)

    return SyncConfig(
        academic_base_url=academic_url,
        lms_base_url=lms_url,
        request_timeout=timeout,
        max_retries=max_retries,
        retry_backoff=retry_backoff,
        log_dir=log_dir,
    )
