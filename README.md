# Nhóm 08 - Chủ đề 01: Tích hợp dữ liệu một chiều (Academic -> LMS)

Dự án mô phỏng hệ thống đồng bộ dữ liệu định danh sinh viên theo **chiều một hướng** từ hệ thống nguồn **Academic** (`academic_db`) sang hệ thống đích **LMS** (`lms_db`) thông qua RESTful API, bảo toàn dữ liệu học tập phía LMS và ghi nhận nhật ký chi tiết theo từng lượt chạy.

---

## 1. Cấu trúc thư mục dự án

```text
khoat/ (Nhom08_ChuDe1_THHT)
├── README.md                  # [C] Hướng dẫn cài đặt, quy ước kỹ thuật & hợp đồng API
├── requirements.txt           # [A] Danh sách thư viện Python (Flask, PyMySQL, python-dotenv, requests, pytest)
├── .env.example               # [A] Tệp cấu hình mẫu kết nối MySQL và cổng dịch vụ
├── .env                       # [Local - .gitignore] Tệp cấu hình thực tế trên máy (DB, cổng dịch vụ)
├── .gitignore                 # Loại trừ .env, .idea/, .pytest_cache/, __pycache__, venv/ và file .log thực tế
├── venv/                      # [Local - .gitignore] Môi trường ảo Python cục bộ
├── data/                      # [A] Dữ liệu giả lập đầu vào (>= 10 sinh viên)
│   ├── academic_seed.csv      # Dữ liệu gốc phía Academic
│   ├── lms_seed.csv           # Dữ liệu ban đầu phía LMS (cố ý lệch email & thiếu 1 SV)
│   └── seed_notes.md          # Ghi chú chi tiết các bản ghi cố ý lệch để viết kịch bản
├── academic_app/              # [A] Hệ thống nguồn Academic (cổng 5001)
│   ├── app.py                 # REST API cung cấp & cập nhật thông tin sinh viên
│   ├── database.py            # Quản lý kết nối tới MySQL database academic_db
│   └── init_db.py             # Tạo bảng students và nạp dữ liệu từ data/academic_seed.csv
├── lms_app/                   # [A] Hệ thống đích LMS (cổng 5002)
│   ├── app.py                 # REST API nhận đồng bộ thông tin định danh sinh viên
│   ├── database.py            # Quản lý kết nối tới MySQL database lms_db
│   └── init_db.py             # Tạo bảng lms_users và nạp dữ liệu từ data/lms_seed.csv
├── sync_service/              # [B] Dịch vụ trung gian đồng bộ Academic -> LMS
│   ├── config.py              # Đọc cấu hình URL hai hệ thống, timeout, số lần retry tối đa
│   ├── validators.py          # Kiểm tra hợp lệ student_id, full_name, định dạng email
│   ├── sync.py                # Lõi đồng bộ, gán run_id, xử lý lỗi và xuất báo cáo lượt chạy
│   └── logs/                  # Thư mục lưu tệp log đồng bộ thực tế
│       ├── .gitkeep           # Giữ thư mục logs/ trên Git
│       └── sync_*.log         # [Local - .gitignore] Các tệp log sinh ra sau mỗi lượt chạy đồng bộ
└── scripts/                   # [B & A] Các script tiện ích khởi chạy và reset demo
    ├── run_all.bat            # [A] Khởi động đồng thời Academic và LMS trên Windows
    ├── run_all.sh             # [A] Khởi động đồng thời Academic và LMS trên Linux/macOS
    ├── reset_data.py          # [B] Đưa 2 CSDL MySQL về trạng thái ban đầu từ data/*.csv
    └── show_state.py          # [B] Truy vấn và in bảng đối chiếu dữ liệu Academic <-> LMS trên console
```

> **Ghi chú:** Các mục đánh dấu `[Local - .gitignore]` cùng các thư mục `__pycache__/` (bytecode Python sinh tự động khi chạy) và `.git/` là thành phần cục bộ trên máy, được loại trừ khỏi Git theo [.gitignore](.gitignore).

---

## 2. Hướng dẫn cài đặt và khởi chạy

### 2.1. Yêu cầu môi trường
- **Python:** 3.10+ (khuyến nghị Python 3.12).
- **MySQL Server:** đang chạy (mặc định `localhost:3306`).
- Thư viện Python trong `requirements.txt`: `Flask==3.0.3`, `PyMySQL==1.1.1`, `python-dotenv==1.0.1`, `requests==2.32.3`, `pytest==8.3.3`.

### 2.2. Cài đặt môi trường ảo và phụ thuộc
Trên Windows (PowerShell / CMD):
```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

Trên Linux / macOS:
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2.3. Cấu hình biến môi trường (`.env`)
Sao chép tệp `.env.example` thành `.env` ở thư mục gốc dự án và cập nhật thông số MySQL phù hợp:
```env
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=123456aa
ACADEMIC_DB=academic_db
LMS_DB=lms_db
ACADEMIC_PORT=5001
LMS_PORT=5002
```

Ngoài các biến trong `.env.example`, `sync_service/config.py` hỗ trợ ghi đè thêm các biến môi trường sau:

| Biến môi trường | Giá trị mặc định | Mô tả |
| :--- | :--- | :--- |
| `ACADEMIC_BASE_URL` | `http://127.0.0.1:5001` | URL gốc dịch vụ Academic (ưu tiên hơn `ACADEMIC_HOST`/`ACADEMIC_PORT`) |
| `ACADEMIC_HOST` / `ACADEMIC_PORT` | `127.0.0.1` / `5001` | Host và cổng Academic khi không đặt `ACADEMIC_BASE_URL` |
| `LMS_BASE_URL` | `http://127.0.0.1:5002` | URL gốc dịch vụ LMS (ưu tiên hơn `LMS_HOST`/`LMS_PORT`) |
| `LMS_HOST` / `LMS_PORT` | `127.0.0.1` / `5002` | Host và cổng LMS khi không đặt `LMS_BASE_URL` |
| `REQUEST_TIMEOUT` | `5.0` | Timeout mỗi HTTP request (giây, tối thiểu `0.1`) |
| `MAX_RETRIES` | `3` | Tổng số lần thử cho mỗi request khi gặp lỗi mạng/timeout/5xx (tối thiểu `1`) |
| `RETRY_BACKOFF` (hoặc `RETRY_DELAY`) | `0.5` | Thời gian nghỉ giữa các lần thử lại (giây, tối thiểu `0.0`) |
| `LOG_DIR` | `sync_service/logs` | Thư mục lưu tệp log đồng bộ |

### 2.4. Khởi tạo và reset dữ liệu mẫu
Cách 1 — Khởi tạo từng dịch vụ:
```powershell
python academic_app/init_db.py
python lms_app/init_db.py
```

Cách 2 — Đưa nhanh cả hai CSDL về trạng thái ban đầu từ `data/academic_seed.csv` và `data/lms_seed.csv`, sau đó đối chiếu trạng thái:
```powershell
python scripts/reset_data.py
python scripts/show_state.py
```

`show_state.py` truy vấn độc lập `academic_db.students` và `lms_db.lms_users`, in bảng đối chiếu cạnh nhau theo `student_id` và đánh dấu các trạng thái `MATCH`, `DIFF (...)`, `ONLY_ACADEMIC`, `ONLY_LMS`.

Dữ liệu khởi tạo gồm **12 sinh viên (`SV001` – `SV012`)**:
- 8 sinh viên khớp hoàn toàn (`SV001`, `SV003`, `SV004`, `SV006`, `SV007`, `SV008`, `SV010`, `SV011`) -> `MATCH`.
- 3 sinh viên lệch `email` giữa Academic và LMS (`SV002`, `SV005`, `SV009`) -> `DIFF (email)`.
- 1 sinh viên mới chỉ có trên Academic (`SV012`) -> `ONLY_ACADEMIC`.

### 2.5. Khởi động dịch vụ và chạy đồng bộ
1. Khởi động đồng thời Academic (`5001`) và LMS (`5002`):
   - Windows: chạy `scripts\run_all.bat`
   - Linux/macOS: chạy `bash scripts/run_all.sh`
   - Hoặc chạy riêng trong 2 terminal: `python academic_app/app.py` và `python lms_app/app.py`.
2. Chạy dịch vụ đồng bộ một chiều:
   ```powershell
   python sync_service/sync.py
   ```
3. (Tùy chọn) Mô phỏng sự cố phía LMS qua biến môi trường trước khi chạy `lms_app/app.py`:
   - `LMS_DELAY_SECONDS=<số giây>`: tạo độ trễ phản hồi để kiểm thử timeout.
   - `LMS_SIMULATE_500=true`: buộc LMS trả HTTP `500` để kiểm thử cơ chế retry.

---

## 3. Quy ước kỹ thuật của `sync_service`

- **Khóa liên kết:** `student_id`.
- **Phạm vi trường đồng bộ (`SYNC_FIELDS`):** chỉ đồng bộ 3 trường định danh `full_name`, `email`, `class_name`.
  - Không gửi sang LMS các trường nội bộ của Academic (`phone`, `updated_at`).
  - Không ghi đè dữ liệu học tập phía LMS (`last_login`, `course_count`).
- **Quy tắc kiểm tra hợp lệ (`sync_service/validators.py`):**
  - Bản ghi phải là đối tượng JSON object (`Mapping`).
  - `student_id`: bắt buộc, kiểu `str`, không rỗng sau `.strip()`.
  - `full_name`: bắt buộc, kiểu `str`, không rỗng sau `.strip()`.
  - `email`: bắt buộc, kiểu `str`, không rỗng, độ dài tối đa `254`, `local-part` tối đa `64`, không bắt đầu/kết thúc bằng `.`, không chứa `..`, khớp regex `EMAIL_PATTERN`.
- **Luồng đối chiếu & xử lý theo `student_id`:**
  1. Gọi `GET /students` từ Academic. Nếu lỗi kết nối/HTTP khác `200`/JSON không hợp lệ -> ghi log `SYSTEM` với trạng thái `FAILED` và kết thúc lượt chạy (mã thoát `1`).
  2. Validate từng bản ghi. Nếu sai -> ghi log `REJECTED` và bỏ qua, không gọi LMS.
  3. Gọi `GET /students/<student_id>` lên LMS:
     - `404` (chưa tồn tại): gọi `POST /students` kèm `student_id`, `full_name`, `email`, `class_name` -> `200`/`201` ghi `SUCCESS` (`INSERT`).
     - `200` (đã tồn tại): so sánh 3 trường `SYNC_FIELDS`:
       - Khớp hoàn toàn -> ghi `SKIPPED` (`no changes`), không gọi `PUT`.
       - Có sai lệch -> gọi `PUT /students/<student_id>` chỉ với 3 trường đồng bộ -> `200` ghi `SUCCESS` cho từng trường đổi.
- **Retry & xử lý lỗi (`_request_with_retry`):**
  - Tự động thử lại tối đa `MAX_RETRIES` lần (nghỉ `RETRY_BACKOFF` giây giữa các lần thử) khi gặp `ConnectionError`, `Timeout`, hoặc HTTP `>= 500`.
  - Không retry khi nhận HTTP `< 500` (`200`, `201`, `400`, `404`...).
  - Khi hết số lần thử vẫn lỗi, ghi log `FAILED` (không làm crash tiến trình) và tiếp tục đồng bộ các sinh viên còn lại.
- **Định dạng log & tổng hợp kết quả:**
  - Mỗi lượt chạy sinh `run_id` dạng `YYYYMMDD_HHMMSS_<6_hex>` và lưu tệp `sync_service/logs/sync_<run_id>.log`.
  - Định dạng dòng log:
    ```text
    thời điểm | run_id | student_id | trường | giá trị cũ -> giá trị mới | trạng thái | thông báo
    ```
  - 4 trạng thái chuẩn: `SUCCESS`, `FAILED`, `SKIPPED`, `REJECTED`.
  - Dòng tổng kết cuối log và console:
    ```text
    SUMMARY | run_id=<run_id> | TOTAL=<n> | SUCCESS=<n> | FAILED=<n> | SKIPPED=<n> | REJECTED=<n> | log=sync_<run_id>.log
    ```

---

## 4. Hợp đồng API (API Contract)

### 4.1. Academic Service (`http://127.0.0.1:5001`)

| Phương thức | Endpoint | Mô tả | Mã phản hồi |
| :--- | :--- | :--- | :--- |
| `GET` | `/students` | Lấy danh sách toàn bộ sinh viên (`ORDER BY student_id`) | `200 OK` |
| `GET` | `/students/<student_id>` | Lấy thông tin chi tiết 1 sinh viên theo mã | `200 OK`, `404 Not Found` |
| `PUT` | `/students/<student_id>` | Cập nhật thông tin sinh viên (`full_name`, `email`, `phone`, `class_name`) | `200 OK`, `400 Bad Request`, `404 Not Found` |

Ví dụ JSON phần tử trả về từ `GET /students`:
```json
{
  "student_id": "SV002",
  "full_name": "Tran Thi Binh",
  "email": "binh.tt.new@edu.vn",
  "phone": "0901000002",
  "class_name": "D24CQCN01",
  "updated_at": "2026-12-01 09:15:00"
}
```

### 4.2. LMS Service (`http://127.0.0.1:5002`)

| Phương thức | Endpoint | Mô tả | Mã phản hồi |
| :--- | :--- | :--- | :--- |
| `GET` | `/students/<student_id>` | Kiểm tra và lấy thông tin sinh viên trên LMS | `200 OK`, `404 Not Found`, `500` (nếu bật giả lập) |
| `POST` | `/students` | Tạo mới tài khoản sinh viên trên LMS (`last_login=NULL`, `course_count=0`) | `201 Created`, `400 Bad Request`, `500` (nếu bật giả lập) |
| `PUT` | `/students/<student_id>` | Cập nhật 3 trường định danh (`full_name`, `email`, `class_name`) | `200 OK`, `400 Bad Request`, `404 Not Found`, `500` (nếu bật giả lập) |

Payload JSON gửi khi tạo mới (`POST /students`):
```json
{
  "student_id": "SV012",
  "full_name": "Ly Thanh Thao",
  "email": "thao.lt@edu.vn",
  "class_name": "D24CQCN04"
}
```

Payload JSON gửi khi cập nhật (`PUT /students/<student_id>`):
```json
{
  "full_name": "Tran Thi Binh",
  "email": "binh.tt.new@edu.vn",
  "class_name": "D24CQCN01"
}
```

Ví dụ JSON trả về từ `GET /students/<student_id>` (hoặc `POST`/`PUT` thành công):
```json
{
  "student_id": "SV002",
  "full_name": "Tran Thi Binh",
  "email": "binh.tt@edu.vn",
  "class_name": "D24CQCN01",
  "last_login": "2026-11-29 14:20:00",
  "course_count": 4
}
```
