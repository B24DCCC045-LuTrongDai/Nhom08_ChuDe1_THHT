# Chủ đề 01 - Tích hợp dữ liệu giữa các hệ thống độc lập nhằm khắc phục Data Silos

## Thành viên nhóm

| MSSV | Họ và tên | Vai trò |
|-------|------------|----------|
| xxx | Thành viên 1 | Academic System |
| xxx | Thành viên 2 | LMS + Sync Service |
| xxx | Thành viên 3 | Testing + Documentation |

---

## Mô tả hệ thống

Hệ thống gồm 3 thành phần:

1. Academic System (nguồn dữ liệu gốc - Source of Truth)
2. LMS System
3. Sync Service dùng để đồng bộ dữ liệu từ Academic sang LMS

---

## Cấu trúc thư mục

project/

├── README.md

├── academic-system/
│   ├── app.py
│   ├── database.db
│   ├── models.py
│   ├── seed_data.py
│   ├── requirements.txt
│   └── api/
│       └── student_api.py

├── lms-system/
│   ├── app.py
│   ├── database.db
│   ├── models.py
│   ├── requirements.txt
│   └── api/
│       └── student_api.py

├── sync-service/
│   ├── sync.py
│   ├── sync.log
│   └── requirements.txt

├── database/
│   ├── academic_schema.sql
│   ├── lms_schema.sql
│   └── sample_data.sql

├── docs/
│   ├── report.docx
│   ├── installation-guide.pdf
│   ├── architecture.png
│   ├── dataflow.png
│   └── test-cases.xlsx

├── screenshots/
│   ├── before_sync.png
│   ├── after_sync.png
│   ├── invalid_email.png
│   └── lms_offline.png

└── demo-data/
    └── students.json

---

## Chức năng chính

### Academic System

- Quản lý thông tin sinh viên
- Cập nhật email sinh viên
- Cung cấp API lấy dữ liệu sinh viên

### LMS System

- Lưu thông tin sinh viên
- Nhận dữ liệu đồng bộ từ hệ thống Academic

### Sync Service

- Đọc dữ liệu từ Academic
- So sánh dữ liệu giữa hai hệ thống
- Đồng bộ dữ liệu sang LMS
- Ghi log kết quả đồng bộ

---

## Kịch bản demo

### Trước đồng bộ

Academic:

SV001 - nguyenvana@gmail.com

LMS:

SV001 - nguyenvana_old@gmail.com

### Thực hiện đồng bộ

python sync-service/sync.py

### Sau đồng bộ

Academic:

SV001 - nguyenvana@gmail.com

LMS:

SV001 - nguyenvana@gmail.com

---

## Test Cases

1. Đồng bộ dữ liệu thành công
2. LMS không hoạt động
3. Email không hợp lệ
4. Sinh viên không tồn tại
5. Đồng bộ nhiều sinh viên cùng lúc

---

## Công nghệ sử dụng

- Python
- FastAPI hoặc Flask
- SQLite
- Postman
- GitHub

---

## Source of Truth

Academic System được chọn làm nguồn dữ liệu có thẩm quyền (Source of Truth).

Mọi thay đổi thông tin sinh viên được thực hiện tại Academic và được đồng bộ sang LMS.