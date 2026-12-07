# BÀI TẬP LỚN: NHẬP MÔN TÍCH HỢP HỆ THỐNG
**Chủ đề 01:** Tích hợp dữ liệu giữa các hệ thống độc lập nhằm khắc phục Data Silos  
**Giảng viên hướng dẫn:** TS. Nguyễn Huy Trung  
**Dự án:** Tích hợp dữ liệu một chiều từ hệ thống nguồn **Academic** (`academic_db`) sang hệ thống đích **LMS** (`lms_db`) thông qua RESTful API, bảo toàn dữ liệu học tập phía LMS và ghi nhận nhật ký chi tiết theo từng lượt chạy.

---

## 1. Phân công thành viên

| Thành viên | Họ và tên | Mã sinh viên | Vai trò | Phạm vi phụ trách | Sản phẩm chính |
| :---: | :--- | :--- | :--- | :--- | :--- |
| **A** | Lữ Trọng Đại | B24DCCC045 | Hệ thống & Demo | `academic_app/`, `lms_app/`, `data/` | Hai ứng dụng Flask có REST API, 2 CSDL MySQL độc lập, dữ liệu giả lập & sơ đồ |
| **B** | Nguyễn Văn Khoát | B24DCCC166 | Đồng bộ & Kiểm thử | `sync_service/`, `scripts/` | Chương trình đồng bộ, log, script tiện ích, kịch bản & bằng chứng kiểm thử |
| **C** | Phạm Đức Duy | B24DCCC096 | Báo cáo & Lý thuyết | Báo cáo nộp riêng, `README.md` | Báo cáo hoàn chỉnh (`.docx`/`.pdf`), tổng hợp sơ đồ, kịch bản & hướng dẫn chạy lại |

---

## 2. Cấu trúc thư mục mã nguồn

```text
Nhom08_ChuDe1_THHT/
├── README.md                         # [C] Hướng dẫn cài đặt, quy ước kỹ thuật, hợp đồng API & thông tin AI
├── requirements.txt                  # [A] Danh sách thư viện Python (Flask, PyMySQL, python-dotenv, requests, pytest)
├── .env.example                      # [A] Tệp cấu hình mẫu kết nối MySQL, cổng dịch vụ & tham số đồng bộ
├── .env                              # [Local - .gitignore] Tệp cấu hình thực tế trên máy
├── .gitignore                        # Loại trừ .env, __pycache__, venv/ và các tệp .log thực tế
│
├── data/                             # [A] Dữ liệu giả lập đầu vào (12 sinh viên: SV001 - SV012)
│   ├── academic_seed.csv             # Dữ liệu gốc phía Academic
│   ├── lms_seed.csv                  # Dữ liệu ban đầu phía LMS (cố ý lệch email 3 SV & thiếu SV012)
│   └── seed_notes.md                 # Ghi chú chi tiết các bản ghi cố ý lệch để viết kịch bản kiểm thử
│
├── academic_app/                     # [A] Hệ thống nguồn Academic (cổng 5001)
│   ├── app.py                        # REST API cung cấp & cập nhật thông tin sinh viên
│   ├── database.py                   # Quản lý kết nối tới MySQL database academic_db
│   └── init_db.py                    # Tạo bảng students và nạp dữ liệu từ data/academic_seed.csv
│
├── lms_app/                          # [A] Hệ thống đích LMS (cổng 5002)
│   ├── app.py                        # REST API tra cứu, thêm mới & nhận đồng bộ thông tin định danh
│   ├── database.py                   # Quản lý kết nối tới MySQL database lms_db
│   └── init_db.py                    # Tạo bảng lms_users và nạp dữ liệu từ data/lms_seed.csv
│
├── sync_service/                     # [B] Dịch vụ trung gian đồng bộ Academic -> LMS
│   ├── config.py                     # Đọc cấu hình URL hai hệ thống, timeout, số lần retry tối đa
│   ├── validators.py                 # Kiểm tra hợp lệ student_id, full_name, định dạng email
│   ├── sync.py                       # Lõi đồng bộ, gán run_id, xử lý lỗi và xuất báo cáo lượt chạy
│   └── logs/                         # Thư mục lưu tệp log đồng bộ thực tế (sync_<run_id>.log)
│
└── scripts/                          # [B & A] Các script tiện ích khởi chạy, reset và đối chiếu dữ liệu
    ├── run_all.bat                   # [A] Khởi động đồng thời Academic (5001) và LMS (5002) trên Windows
    ├── run_all.sh                    # [A] Khởi động đồng thời Academic (5001) và LMS (5002) trên Linux/macOS
    ├── reset_data.py                 # [B] Đưa 2 CSDL MySQL về trạng thái ban đầu từ data/*.csv
    └── show_state.py                 # [B] Truy vấn và in bảng đối chiếu dữ liệu Academic <-> LMS trên console
```

---

## 3. Sản phẩm nộp và vị trí tương ứng

| Yêu cầu của đề bài | Vị trí lưu trữ / nộp bài |
| :--- | :--- |
| Báo cáo (mô tả bài toán, cơ sở lý thuyết, kiến trúc, luồng dữ liệu) | Tệp báo cáo hoàn chỉnh (`.docx` / `.pdf`) nộp tại đường dẫn báo cáo riêng |
| Mã nguồn, tệp cấu hình, dữ liệu giả lập | Kho mã nguồn GitHub (`academic_app/`, `lms_app/`, `sync_service/`, `scripts/`, `data/`, `.env.example`) |
| Hướng dẫn cài đặt và chạy lại demo | Mục 4 của `README.md` này và Phụ lục E trong tệp báo cáo |
| Bằng chứng kiểm thử và nhận xét kết quả | Chương 4, Phụ lục B–D trong tệp báo cáo và các tệp log mẫu tại `sync_service/logs/` |
| Nêu ngắn gọn các công cụ AI đã sử dụng | Mục 7 của `README.md` này và Phụ lục F trong tệp báo cáo |

---

## 4. Hướng dẫn cài đặt và chạy lại demo

### 4.1. Yêu cầu môi trường
- **Python:** 3.10+ (khuyến nghị Python 3.12).
- **MySQL / MariaDB Server:** đang chạy (mặc định `localhost:3306`, có thể bật qua XAMPP Control Panel hoặc MySQL Server độc lập).
- **Thư viện Python** (khai báo trong `requirements.txt`): `Flask==3.0.3`, `PyMySQL==1.1.1`, `python-dotenv==1.0.1`, `requests==2.32.3`, `pytest==8.3.3`.

### 4.2. Cài đặt môi trường ảo và thư viện
**Trên Windows (PowerShell / CMD):**
```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

**Trên Linux / macOS:**
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 4.3. Cấu hình biến môi trường (`.env`)
Sao chép tệp `.env.example` thành `.env` ở thư mục gốc dự án và điền thông số kết nối MySQL trên máy (nếu dùng XAMPP không mật khẩu thì để trống `DB_PASSWORD=`):

```env
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=
ACADEMIC_DB=academic_db
LMS_DB=lms_db
ACADEMIC_PORT=5001
LMS_PORT=5002
```

Ngoài các tham số kết nối cơ bản, `sync_service/config.py` hỗ trợ tùy chỉnh thêm các biến môi trường sau:

| Biến môi trường | Giá trị mặc định | Mô tả |
| :--- | :--- | :--- |
| `ACADEMIC_BASE_URL` | `http://127.0.0.1:5001` | URL gốc dịch vụ Academic (ưu tiên hơn `ACADEMIC_HOST`/`ACADEMIC_PORT`) |
| `LMS_BASE_URL` | `http://127.0.0.1:5002` | URL gốc dịch vụ LMS (ưu tiên hơn `LMS_HOST`/`LMS_PORT`) |
| `REQUEST_TIMEOUT` | `5.0` | Thời gian chờ tối đa cho mỗi HTTP request (giây) |
| `MAX_RETRIES` | `3` | Số lần thử tối đa khi gặp lỗi mạng, timeout hoặc HTTP `>= 500` |
| `RETRY_BACKOFF` | `0.5` | Thời gian nghỉ giữa các lần thử lại (giây) |
| `LOG_DIR` | `sync_service/logs` | Thư mục lưu tệp log đồng bộ |

### 4.4. Quy trình chạy lại demo từ đầu
```powershell
# Bước 1: Tạo 2 CSDL độc lập (academic_db, lms_db) và nạp dữ liệu mẫu 12 sinh viên
python scripts/reset_data.py
# (Hoặc chạy riêng từng ứng dụng: python academic_app/init_db.py và python lms_app/init_db.py)

# Bước 2: Xem trạng thái lệch dữ liệu trước khi đồng bộ
python scripts/show_state.py

# Bước 3: Khởi động đồng thời 2 dịch vụ (Academic: cổng 5001, LMS: cổng 5002)
scripts\run_all.bat            # Linux/macOS: bash scripts/run_all.sh

# Bước 4: Mở terminal khác (đã bật venv) và chạy dịch vụ đồng bộ một chiều
python sync_service/sync.py

# Bước 5: Đối chiếu lại trạng thái dữ liệu sau khi đồng bộ
python scripts/show_state.py
```

*(Tùy chọn mô phỏng sự cố phía LMS khi kiểm thử ngoại lệ: đặt `LMS_SIMULATE_500=true` để giả lập lỗi HTTP 500 hoặc `LMS_DELAY_SECONDS=6` để giả lập phản hồi chậm gây timeout).*

---

## 5. Quy ước kỹ thuật đồng bộ & Kịch bản kiểm thử

### 5.1. Cơ chế đồng bộ của `sync_service`
- **Khóa liên kết:** `student_id`.
- **Phạm vi trường đồng bộ (`SYNC_FIELDS`):** chỉ đồng bộ một chiều 3 trường định danh `full_name`, `email`, `class_name` từ Academic sang LMS.
  - Không gửi sang LMS các trường nội bộ của Academic (`phone`, `updated_at`).
  - Không ghi đè dữ liệu hoạt động học tập thuộc quyền sở hữu của LMS (`last_login`, `course_count`).
- **Kiểm tra hợp lệ (`sync_service/validators.py`):** kiểm tra `student_id` không rỗng, `full_name` không rỗng, `email` đúng định dạng chuẩn. Bản ghi vi phạm bị đánh dấu `REJECTED`, ghi log nguyên nhân và bỏ qua, không làm dừng lượt đồng bộ.
- **Xử lý lỗi & Retry:** tự động thử lại tối đa `MAX_RETRIES` (3 lần) khi LMS ngừng hoạt động (`ConnectionError`), quá thời gian chờ (`Timeout`) hoặc trả lỗi HTTP `>= 500`. Hết số lần thử sẽ ghi `FAILED` và tiếp tục xử lý bản ghi kế tiếp.
- **Định dạng log (`sync_service/logs/sync_<run_id>.log`):**
  ```text
  thời điểm | run_id | student_id | trường | giá trị cũ -> giá trị mới | trạng thái | thông báo
  ```
  - 4 trạng thái chuẩn: `SUCCESS`, `FAILED`, `SKIPPED`, `REJECTED`.

### 5.2. Danh sách 5 kịch bản kiểm thử

| # | Kịch bản kiểm thử | Kết quả mong đợi |
| :---: | :--- | :--- |
| 1 | Đổi email 1 sinh viên ở Academic (`PUT /students/<id>`), rồi chạy đồng bộ | LMS cập nhật đúng email mới, giữ nguyên `last_login` và `course_count`; log ghi `SUCCESS` |
| 2 | Đồng bộ toàn bộ 12 sinh viên từ trạng thái khởi tạo (có 3 SV lệch email & `SV012` mới) | Cập nhật 3 SV lệch email (`PUT`), thêm mới `SV012` (`POST`), bỏ qua 8 SV đã khớp (`SKIPPED`) |
| 3 | Tắt service LMS rồi chạy đồng bộ; sau đó bật lại LMS và đồng bộ lần nữa | Lần 1 retry đủ 3 lần rồi ghi `FAILED` (không crash); lần 2 đồng bộ bù thành công (`SUCCESS`) |
| 4 | Dữ liệu không hợp lệ (email sai định dạng, thiếu `student_id` hoặc `full_name`) | Bản ghi lỗi bị từ chối (`REJECTED`) và ghi log; các bản ghi hợp lệ khác vẫn đồng bộ bình thường |
| 5 | Chạy đồng bộ lần hai liên tiếp khi không có thay đổi nào ở Academic | Toàn bộ 12 bản ghi đều ở trạng thái `SKIPPED`, không tạo lệnh cập nhật thừa |

Chi tiết các bước thực hiện, bảng đối chiếu dữ liệu và ảnh bằng chứng kiểm thử được trình bày đầy đủ trong tệp báo cáo nộp riêng (Chương 4 và Phụ lục B–D), kèm các tệp log chạy thực tế tại `sync_service/logs/`.

---

## 6. Hợp đồng API (API Contract)

### 6.1. Academic Service (`http://127.0.0.1:5001`)

| Phương thức | Endpoint | Mô tả | Mã phản hồi |
| :---: | :--- | :--- | :--- |
| `GET` | `/students` | Lấy danh sách toàn bộ sinh viên (`ORDER BY student_id`) | `200 OK` |
| `GET` | `/students/<student_id>` | Lấy thông tin chi tiết 1 sinh viên theo mã | `200 OK`, `404 Not Found` |
| `PUT` | `/students/<student_id>` | Cập nhật thông tin sinh viên (`full_name`, `email`, `phone`, `class_name`) | `200 OK`, `400 Bad Request`, `404 Not Found` |

**Ví dụ JSON phần tử trả về từ `GET /students`:**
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

### 6.2. LMS Service (`http://127.0.0.1:5002`)

| Phương thức | Endpoint | Mô tả | Mã phản hồi |
| :---: | :--- | :--- | :--- |
| `GET` | `/students/<student_id>` | Kiểm tra và lấy thông tin sinh viên trên LMS | `200 OK`, `404 Not Found`, `500` (giả lập) |
| `POST` | `/students` | Tạo mới sinh viên chưa có trên LMS (`last_login=NULL`, `course_count=0`) | `201 Created`, `400 Bad Request`, `500` (giả lập) |
| `PUT` | `/students/<student_id>` | Cập nhật 3 trường định danh (`full_name`, `email`, `class_name`) | `200 OK`, `400 Bad Request`, `404 Not Found`, `500` (giả lập) |

**Payload JSON gửi khi tạo mới (`POST /students`):**
```json
{
  "student_id": "SV012",
  "full_name": "Ly Thanh Thao",
  "email": "thao.lt@edu.vn",
  "class_name": "D24CQCN04"
}
```

**Payload JSON gửi khi cập nhật (`PUT /students/<student_id>`):**
```json
{
  "full_name": "Tran Thi Binh",
  "email": "binh.tt.new@edu.vn",
  "class_name": "D24CQCN01"
}
```

**Ví dụ JSON trả về từ `GET /students/<student_id>` (hoặc `POST`/`PUT` thành công):**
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

---

## 7. Công cụ AI hỗ trợ trong quá trình thực hiện

Nhóm sử dụng các công cụ AI ở mức độ hỗ trợ tham khảo kỹ thuật, gợi ý mã mẫu và biên tập tài liệu; toàn bộ mã nguồn, dữ liệu thực nghiệm và nội dung báo cáo đều do các thành viên trực tiếp chạy kiểm chứng và chịu trách nhiệm:

| Thành viên | Công cụ AI sử dụng | Mục đích hỗ trợ | Kiểm chứng của thành viên |
| :--- | :--- | :--- | :--- |
| **A – Lữ Trọng Đại** (`B24DCCC045`) | **Gemini** | Gợi ý cấu trúc dự án, mã mẫu khởi tạo 2 CSDL MySQL (`init_db.py`), xây dựng 6 endpoint REST API bằng Flask (`academic_app`, `lms_app`), tạo dữ liệu giả lập 12 sinh viên và vẽ sơ đồ kiến trúc/luồng dữ liệu. | Trực tiếp chạy kiểm thử toàn bộ 6 endpoint API, kiểm tra schema/dữ liệu trên phpMyAdmin và xác nhận tính độc lập giữa `academic_db` và `lms_db`. |
| **B – Nguyễn Văn Khoát** (`B24DCCC166`) | **Antigravity** | Hỗ trợ gợi ý cấu trúc dịch vụ trung gian `sync_service/` (`config.py`, `validators.py`, `sync.py`), cơ chế retry/ghi log và các script đối chiếu/reset dữ liệu (`reset_data.py`, `show_state.py`). | Tự chạy thực nghiệm toàn bộ 5 kịch bản đồng bộ, kiểm tra mã `run_id`, log thực tế và thực hiện các bộ kiểm thử API/unit test. |
| **C – Phạm Đức Duy** (`B24DCCC096`) | **ChatGPT** | Hỗ trợ rà soát bố cục báo cáo, chuẩn hóa thuật ngữ tích hợp hệ thống, biên tập hướng dẫn cài đặt và tổng hợp nội dung tài liệu kỹ thuật. | Đối chiếu toàn bộ nội dung báo cáo với mã nguồn thực tế, số liệu log và ảnh chụp minh chứng của nhóm trước khi xuất bản nộp bài. |

---

## 8. Quy ước làm việc chung (một nhánh `main`)

- Chỉ tạo và sửa tệp trong phạm vi thư mục mình phụ trách; trường hợp cần sửa thư mục của thành viên khác phải thông báo trước trên nhóm.
- **Luôn chạy `git pull --rebase origin main` trước khi bắt đầu làm việc và trước khi `git push`.**
- Chia nhỏ commit, đặt thông điệp rõ ràng kèm tiền tố người thực hiện, ví dụ: `[A] them API PUT sinh vien Academic`.
- Tuyệt đối không commit tệp `.env` (chứa cấu hình/mật khẩu cục bộ), thư mục `venv/` và các tệp `.log` chạy thử nghiệm; sử dụng `.env.example` và `scripts/reset_data.py` để tái hiện môi trường.