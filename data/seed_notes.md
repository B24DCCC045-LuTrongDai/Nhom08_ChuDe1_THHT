# Ghi chú dữ liệu giả lập (Seed Data)

Bộ dữ liệu gồm **12 sinh viên giả lập** (`SV001` – `SV012`), phân chia thành 3 nhóm phục vụ kiểm thử tích hợp:

1. **Nhóm khớp dữ liệu (8 sinh viên):** `SV001`, `SV003`, `SV004`, `SV006`, `SV007`, `SV008`, `SV010`, `SV011` có thông tin định danh (`full_name`, `email`, `class_name`) giống nhau hoàn toàn giữa `academic_db` và `lms_db`. Khi chạy đồng bộ lần đầu sẽ ở trạng thái `SKIPPED`.
2. **Nhóm lệch địa chỉ email (3 sinh viên):**
   - `SV002` (Tran Thi Binh): Academic là `binh.tt.new@edu.vn` | LMS đang lưu bản cũ `binh.tt@edu.vn`.
   - `SV005` (Hoang Quoc Dat): Academic là `dat.hq2026@edu.vn` | LMS đang lưu bản cũ `dat.hq@edu.vn`.
   - `SV009` (Do Quang Minh): Academic là `minh.dq.it@edu.vn` | LMS đang lưu bản cũ `minh.dq@edu.vn`.
3. **Nhóm sinh viên mới chưa có trên LMS (1 sinh viên):**
   - `SV012` (Ly Thanh Thao): Đã có trong `academic_db.students` (`thao.lt@edu.vn`) nhưng chưa tồn tại trong `lms_db.lms_users`. Dùng để kiểm thử luồng thêm mới (`POST /students`).