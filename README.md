# Hệ thống quản lý thư viện (Django + Django REST framework + MySQL)

Hệ thống quản lý thư viện gồm **website** (cổng độc giả và cổng thủ thư) và **REST API** dùng chung một lõi nghiệp vụ.
Đăng nhập, phân quyền theo vai trò, quản lý sách – tác giả – thể loại, quản lý độc giả, mượn – trả – gia hạn,
tính phạt quá hạn, tra cứu cơ bản và nâng cao, thống kê. Có sẵn Swagger UI tại `/api/docs/`.

## 1. Yêu cầu

- Python 3.10 trở lên
- MySQL 8.x (đã cài và đang chạy)
- Git (không bắt buộc)

## 2. Cài đặt

Mở terminal tại thư mục dự án (thư mục có tệp `manage.py`).

```bash
# 1) Tạo và kích hoạt môi trường ảo
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS / Linux

# 2) Cài thư viện
pip install -r requirements.txt

# 3) Tạo tệp cấu hình
copy .env.example .env         # Windows
# cp .env.example .env         # macOS / Linux
```

> Nếu `pip install mysqlclient` báo lỗi: cài `pip install pymysql` (dự án tự nhận ra và dùng PyMySQL thay thế),
> hoặc cài các thư viện phát triển của MySQL theo hệ điều hành của bạn.

## 3. Tạo cơ sở dữ liệu MySQL

1. Mở `sql/create_database.sql`, đổi `Thay_Mat_Khau_Cua_Ban` thành mật khẩu bạn muốn.
2. Chạy script bằng tài khoản quản trị MySQL:

   ```bash
   mysql -u root -p < sql/create_database.sql
   ```

3. Mở tệp `.env`, sửa `DB_PASSWORD` cho đúng mật khẩu ở bước 1 (các giá trị khác giữ nguyên nếu dùng đúng script).

> Chưa cài MySQL, chỉ muốn chạy thử nhanh? Đặt `DB_ENGINE=sqlite` trong `.env` (dùng tệp `db.sqlite3`).
> Khi nộp bài và demo, nên dùng MySQL đúng yêu cầu đề tài.

## 4. Tạo bảng và dữ liệu mẫu

```bash
python manage.py makemigrations accounts catalog circulation
python manage.py migrate
python manage.py seed_demo
```

`makemigrations` sinh các tệp migration mô tả cấu trúc bảng từ models; `migrate` áp dụng chúng vào MySQL;
`seed_demo` tạo tài khoản, thể loại, tác giả, sách và vài phiếu mượn mẫu.

## 5. Chạy ứng dụng

```bash
python manage.py runserver
```

- Website (trang chủ, tra cứu): http://127.0.0.1:8000/
- Cổng thủ thư: http://127.0.0.1:8000/quan-ly/ (đăng nhập `thuthu`)
- Swagger UI (thử API): http://127.0.0.1:8000/api/docs/
- Trang quản trị Django: http://127.0.0.1:8000/admin/ (đăng nhập `admin`)

### Cách đăng nhập trong Swagger UI

1. Mở `POST /api/auth/login/` → **Try it out** → nhập `{"username": "thuthu", "password": "Thuthu@123"}` → **Execute**.
2. Sao chép giá trị `token` trong kết quả.
3. Bấm nút **Authorize** (góc phải phía trên), nhập: `Token <mã token>` (có chữ `Token` và một dấu cách) → **Authorize**.
4. Từ đây các API cần đăng nhập sẽ chạy được.

### Tài khoản demo

| Tên đăng nhập | Mật khẩu     | Vai trò        |
|---------------|--------------|----------------|
| admin         | Admin@123    | Quản trị viên  |
| thuthu        | Thuthu@123   | Thủ thư        |
| docgia1..3    | Docgia@123   | Độc giả        |

## 5b. Chức năng của website

**Cổng độc giả** (mọi người xem được; mượn và gia hạn cần đăng nhập):
trang chủ (sách mới, được mượn nhiều, thể loại), tra cứu cơ bản và nâng cao (nhan đề, tác giả, ISBN, nhà xuất bản,
thể loại, loại tài liệu, khoảng năm, còn trong kho, kết hợp VÀ/HOẶC, sắp xếp), chi tiết sách và vị trí kệ,
đăng ký, đăng nhập, **Tài khoản của tôi** (đang mượn, hạn trả, gia hạn, tiền phạt, lịch sử, sửa thông tin, đổi mật khẩu),
trang giới thiệu, giờ mở cửa và quy định.

**Cổng thủ thư** (`/quan-ly/`, chỉ Thủ thư và Quản trị viên): tổng quan (thống kê, phiếu quá hạn),
quầy mượn trả (lập phiếu theo tên đăng nhập và ISBN, trả sách, gia hạn, lọc phiếu), quản lý sách,
thể loại, tác giả, độc giả (tạo, khóa, mở khóa, xem lịch sử) và tiền phạt (ghi nhận đã thu).

Giờ mở cửa, địa chỉ, email, điện thoại hiển thị trên website là **giá trị mẫu**: sửa `LIBRARY_INFO` trong `config/settings.py`.

## 6. Chạy kiểm thử

```bash
python manage.py test
```

Khi dùng MySQL, tài khoản trong `.env` cần quyền tạo CSDL tạm `test_library_db` (script ở mục 3 đã cấp sẵn).
Muốn chạy test mà không cần MySQL: `set DB_ENGINE=sqlite` (Windows) hoặc `DB_ENGINE=sqlite python manage.py test` (macOS/Linux).

## 7. Cấu trúc thư mục

```
config/         cấu hình dự án (settings.py, urls.py, phân trang, lỗi nghiệp vụ)
portal/         giao diện web: views_reader.py, views_staff.py, forms, search.py, templates, static
accounts/       người dùng, vai trò, đăng ký, đăng nhập, phân quyền
catalog/        sách, tác giả, thể loại; tìm kiếm, lọc, phân trang
circulation/    mượn, trả, gia hạn, tiền phạt, thống kê
  services.py   toàn bộ nghiệp vụ mượn/trả chạy trong giao dịch (transaction)
  management/commands/seed_demo.py   tạo dữ liệu mẫu
sql/            script tạo cơ sở dữ liệu MySQL
```

## 8. Quy tắc nghiệp vụ

Chỉnh trong `config/settings.py`, mục `LIBRARY`:

| Quy tắc                                  | Mặc định                    |
|------------------------------------------|-----------------------------|
| Số sách mượn đồng thời tối đa / độc giả  | 5 cuốn                      |
| Thời hạn mượn                            | 14 ngày                     |
| Gia hạn                                  | tối đa 1 lần, mỗi lần 7 ngày|
| Tiền phạt quá hạn                        | 2.000 đồng / cuốn / ngày    |

Mượn sách chạy trong `transaction.atomic()` và khóa dòng sách bằng `select_for_update()` để hai yêu cầu
đồng thời không cùng mượn cuốn sách cuối cùng.

## 9. Danh sách API chính

| Nhóm       | Phương thức và đường dẫn                           | Quyền                              |
|------------|----------------------------------------------------|------------------------------------|
| Xác thực   | `POST /api/auth/register/`, `POST /api/auth/login/`| Mọi người                          |
|            | `POST /api/auth/logout/`, `GET /api/auth/me/`      | Đã đăng nhập                       |
| Người dùng | `GET /api/users/`, `GET/PATCH /api/users/{id}/`    | Thủ thư, Quản trị viên             |
| Sách       | `GET /api/books/`, `GET /api/books/{id}/`          | Mọi người                          |
|            | `POST/PUT/PATCH/DELETE /api/books/...`             | Thủ thư, Quản trị viên             |
| Thể loại, tác giả | `/api/categories/`, `/api/authors/`         | Xem: mọi người; ghi: thủ thư       |
| Mượn, trả  | `POST /api/loans/` (lập phiếu mượn)                | Thủ thư, Quản trị viên             |
|            | `POST /api/loans/{id}/return/`                     | Thủ thư, Quản trị viên             |
|            | `POST /api/loans/{id}/renew/`                      | Độc giả (phiếu của mình), Thủ thư  |
|            | `GET /api/loans/`, `GET /api/loans/{id}/`          | Độc giả chỉ thấy phiếu của mình    |
| Tiền phạt  | `GET /api/fines/`, `POST /api/fines/{id}/pay/`     | Xem: đã đăng nhập; thu: thủ thư    |
| Thống kê   | `GET /api/stats/top-books/`, `GET /api/stats/overdue/` | Thủ thư, Quản trị viên         |

Tìm kiếm sách: `GET /api/books/?search=clean&category=1&available=true&ordering=title&page=1&page_size=10`.

Lập phiếu mượn: `POST /api/loans/` với nội dung `{"user": <id độc giả>, "book": <id sách>}`.
