-- Script tạo cơ sở dữ liệu cho Hệ thống quản lý thư viện (MySQL 8.x)
-- Chạy bằng tài khoản có quyền quản trị (ví dụ root):
--     mysql -u root -p < sql/create_database.sql
--
-- LƯU Ý: đổi 'Thay_Mat_Khau_Cua_Ban' thành mật khẩu của bạn và ghi đúng
-- mật khẩu đó vào tệp .env (DB_PASSWORD).
-- Các bảng KHÔNG được tạo ở đây mà do Django tạo qua migration:
--     python manage.py makemigrations accounts catalog circulation
--     python manage.py migrate

CREATE DATABASE IF NOT EXISTS library_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'library_user'@'localhost' IDENTIFIED BY 'Thay_Mat_Khau_Cua_Ban';

GRANT ALL PRIVILEGES ON library_db.* TO 'library_user'@'localhost';

-- Django tự tạo CSDL tạm "test_library_db" khi chạy "python manage.py test"
GRANT ALL PRIVILEGES ON test_library_db.* TO 'library_user'@'localhost';

FLUSH PRIVILEGES;
