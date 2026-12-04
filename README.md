# Bài tập lớn: Nhập môn Tích hợp hệ thống
## Chủ đề 01: Tích hợp dữ liệu giữa các hệ thống độc lập nhằm khắc phục Data Silos

Giảng viên: TS. Nguyễn Huy Trung

| Thành viên | Vai trò | Thư mục phụ trách chính |
|---|---|---|
| A: _Lữ Trọng Đại_ | Hệ thống và Demo | `academic_app/`, `lms_app/`, `data/` |
| B: _Nguyễn Văn Khoát_ | Đồng bộ và Kiểm thử | `sync_service/`, `tests/`, `scripts/` |
| C: _Phạm Đức Duy_ | Báo cáo và Lý thuyết | `docs/`, `README.md` |

# BÀI TẬP LỚN: NHẬP MÔN TÍCH HỢP HỆ THỐNG
**Chủ đề 01:** Tích hợp dữ liệu giữa các hệ thống độc lập nhằm khắc phục Data Silos  
**Giảng viên hướng dẫn:** TS. Nguyễn Huy Trung

---

## 1. Phân công thành viên

| Thành viên | Họ và tên | Mã sinh viên | Vai trò | Thư mục chính | Sản phẩm chính |
| :---: | :--- | :--- | :--- | :--- | :--- |
| **A** | _Lữ Trọng Đại_ | _B24DCCC045_ | Hệ thống & Demo | `academic_app/`, `lms_app/`, `data/` | Hai ứng dụng Flask có API và 2 CSDL MySQL riêng, dữ liệu giả lập |
| **B** | _Nguyễn Văn Khoát_ | _B24DCCC166_ | Đồng bộ & Kiểm thử | `sync_service/`, `tests/`, `scripts/` | Chương trình đồng bộ, log, script tiện ích, kịch bản & bằng chứng kiểm thử |
| **C** | _Phạm Đức Duy_ | _B24DCCC096_ | Báo cáo & Lý thuyết | `docs/`, `README.md` | Báo cáo, sơ đồ kiến trúc & luồng dữ liệu, slide, hướng dẫn chạy lại |

---

## 2. Cấu trúc thư mục dự án

```text
NhomX_ChuDe01_TichHopDuLieu/
├── README.md                         # [C] Hướng dẫn cài đặt, quy ước kỹ thuật & hợp đồng API
├── requirements.txt                  # [A] Danh sách thư viện Python (Flask, PyMySQL, python-dotenv, requests, pytest)
├── .env.example                      # [A] Tệp cấu hình mẫu kết nối MySQL và cổng dịch vụ
├── .gitignore                        # Loại trừ .env, __pycache__, môi trường ảo và file .log thực tế
│
├── data/                             # [A] Dữ liệu giả lập đầu vào (>= 10 sinh viên)
│   ├── academic_seed.csv             # Dữ liệu gốc phía Academic
│   ├── lms_seed.csv                  # Dữ liệu ban đầu phía LMS (cố ý lệch email & thiếu 1 SV)
│   └── seed_notes.md                 # Ghi chú chi tiết các bản ghi cố ý lệch để B và C viết kịch bản
│
├── academic_app/                     # [A] Hệ thống nguồn Academic (cổng 5001)
│   ├── app.py                        # REST API cung cấp & cập nhật thông tin sinh viên
│   ├── database.py                   # Quản lý kết nối tới MySQL database academic_db
│   └── init_db.py                    # Tạo bảng students và nạp dữ liệu từ data/academic_seed.csv
│
├── lms_app/                          # [A] Hệ thống đích LMS (cổng 5002)
│   ├── app.py                        # REST API nhận đồng bộ thông tin định danh sinh viên
│   ├── database.py                   # Quản lý kết nối tới MySQL database lms_db
│   └── init_db.py                    # Tạo bảng lms_users và nạp dữ liệu từ data/lms_seed.csv
│
├── sync_service/                     # [B] Dịch vụ trung gian đồng bộ Academic -> LMS
│   ├── config.py                     # Đọc cấu hình URL hai hệ thống, timeout, số lần retry tối đa
│   ├── validators.py                 # Kiểm tra hợp lệ student_id, full_name, định dạng email
│   ├── sync.py                       # Lõi đồng bộ, gán run_id, xử lý lỗi và xuất báo cáo lượt chạy
│   └── logs/                         # Thư mục lưu tệp log đồng bộ thực tế
│       └── .gitkeep
│
├── scripts/                          # [B & A] Các script tiện ích khởi chạy và reset demo
│   ├── run_all.bat                   # [A] Khởi động đồng thời Academic và LMS trên Windows
│   ├── run_all.sh                    # [A] Khởi động đồng thời Academic và LMS trên Linux/macOS
│   ├── reset_data.py                 # [B] Đưa 2 CSDL MySQL về trạng thái ban đầu từ data/*.csv
│   └── show_state.py                 # [B] In bảng đối chiếu dữ liệu Academic và LMS cạnh nhau
│
├── tests/                            # [B] Kịch bản, mã kiểm thử và bằng chứng thực nghiệm
│   ├── scenarios.md                  # Mô tả chi tiết 5 kịch bản kiểm thử & kết quả thực tế
│   ├── test_sync.py                  # Kiểm thử tự động các kịch bản chính bằng pytest
│   ├── postman/
│   │   └── collection.json           # Bộ request Postman (200, 201, 400, 404) cho cả hai API
│   └── evidence/                     # Ảnh chụp màn hình, output và log theo 4 nhóm kịch bản
│       ├── 01_sync_happy_path/       # Kịch bản 1 & 2: Đổi email, đồng bộ lệch & thêm mới
│       ├── 02_lms_unavailable/       # Kịch bản 3: Tắt LMS -> retry -> FAILED -> bật lại -> SUCCESS
│       ├── 03_invalid_data/          # Kịch bản 4: Email sai định dạng/thiếu mã SV -> REJECTED
│       └── 04_no_change_skipped/     # Kịch bản 5: Chạy lại khi không đổi dữ liệu -> SKIPPED
│
└── docs/                             # [C] Báo cáo, sơ đồ thiết kế và slide bảo vệ
    ├── diagrams/                     # File nguồn (draw.io/Mermaid) và ảnh xuất sơ đồ kiến trúc, luồng dữ liệu
    ├── report/                       # Tệp báo cáo hoàn chỉnh (.docx và .pdf)
    ├── slides/                       # Slide thuyết trình (.pptx)
    └── ai_tools.md                   # Tổng hợp ngắn gọn công cụ AI nhóm đã sử dụng
```

## 3. Sản phẩm nộp và vị trí tương ứng

| Yêu cầu của đề | Nằm ở đâu |
|---|---|
| Báo cáo (bài toán, kiến thức, kiến trúc, luồng dữ liệu) | `docs/report/`, `docs/diagrams/` |
| Mã nguồn, tệp cấu hình, dữ liệu giả lập | `academic_app/`, `lms_app/`, `sync_service/`, `data/` |
| Hướng dẫn cài đặt và chạy lại demo | Mục 4 của README này |
| Bằng chứng kiểm thử và nhận xét kết quả | `tests/`, phần kết quả trong báo cáo |
| Nêu công cụ AI đã dùng | `docs/ai_tools.md` |

## 4. Hướng dẫn cài đặt và chạy lại demo

> _(B và A cập nhật khi code xong; mọi người chạy thử theo đúng các bước này trên máy sạch trước khi nộp)_

```bash
# 1. Cài thư viện
python -m venv venv
venv\Scripts\activate          # Linux/macOS: source venv/bin/activate
pip install -r requirements.txt

# 2. Khởi tạo dữ liệu
python scripts/reset_data.py

# 3. Chạy 2 ứng dụng (Academic: cổng 5001, LMS: cổng 5002)
scripts\run_all.bat            # Linux/macOS: bash scripts/run_all.sh

# 4. Xem trạng thái trước đồng bộ
python scripts/show_state.py

# 5. Giả lập đổi email ở Academic (qua Postman hoặc curl), rồi chạy đồng bộ
python sync_service/sync.py

# 6. Xem trạng thái sau đồng bộ và log
python scripts/show_state.py
```

## 5. Kịch bản kiểm thử

| # | Kịch bản | Kết quả mong đợi |
|---|---|---|
| 1 | Đổi email 1 sinh viên ở Academic, đồng bộ | LMS cập nhật đúng email, có log SUCCESS |
| 2 | Đồng bộ toàn bộ 10+ sinh viên (có bản ghi lệch sẵn) | Chỉ bản ghi lệch được cập nhật |
| 3 | Tắt LMS rồi đồng bộ | Log FAILED, không crash; bật lại và đồng bộ lại thành công |
| 4 | Dữ liệu không hợp lệ (email sai định dạng, thiếu mã SV) | Bản ghi bị từ chối và ghi log, không ảnh hưởng bản ghi khác |
| 5 | Chạy đồng bộ lần 2 liên tiếp | Không có thay đổi thừa |

Chi tiết và kết quả thực tế: `tests/scenarios.md`.

## 6. Quy ước làm việc chung (một nhánh `main`)

- Chỉ sửa trong thư mục mình phụ trách. Cần sửa thư mục của người khác thì báo trước.
- **Luôn `git pull --rebase` trước khi bắt đầu làm và trước khi `git push`.**
- Commit nhỏ, thường xuyên, message rõ ràng, có tiền tố người làm, ví dụ: `[A] thêm API PUT sinh viên Academic`.
- Không commit file `.db` và log chạy thực tế (đã có trong `.gitignore`). Dùng `reset_data.py` và `data/*.csv` để dựng lại dữ liệu.
- File Word, ảnh, slide là file nhị phân, không sửa cùng lúc. Báo trong nhóm ai đang sửa file nào.
- Thống nhất sớm: endpoint và định dạng JSON giữa Academic, LMS và `sync_service` (ghi vào mục 7).

## 7. Hợp đồng API (thống nhất giữa A và B)

> _(A điền khi chốt; B và C đọc từ đây)_

| Hệ thống | Method | Endpoint | Mô tả |
|---|---|---|---|
| Academic | GET | `/students` | Danh sách sinh viên |
| Academic | GET | `/students/<id>` | Chi tiết 1 sinh viên |
| Academic | PUT | `/students/<id>` | Cập nhật (ví dụ đổi email) |
| LMS | GET | `/students/<id>` | Chi tiết 1 sinh viên |
| LMS | PUT | `/students/<id>` | Cập nhật từ sync_service |
| LMS | POST | `/students` | Thêm mới nếu chưa có |