"""Tạo dữ liệu mẫu để trình diễn: tài khoản, thể loại, tác giả, sách, phiếu mượn.

Chạy:  python manage.py seed_demo
Có thể chạy nhiều lần: dữ liệu đã có sẽ không bị tạo lại.
"""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from catalog.models import Author, Book, Category
from circulation import services
from circulation.models import Fine, Loan

User = get_user_model()

USERS = [
    # username, mật khẩu, vai trò, họ tên, email
    ("admin", "Admin@123", "admin", "Quản Trị Viên", "admin@example.com"),
    ("thuthu", "Thuthu@123", "librarian", "Nguyễn Thị Thủ Thư", "thuthu@example.com"),
    ("docgia1", "Docgia@123", "reader", "Trần Văn An", "docgia1@example.com"),
    ("docgia2", "Docgia@123", "reader", "Lê Thị Bình", "docgia2@example.com"),
    ("docgia3", "Docgia@123", "reader", "Phạm Văn Cường", "docgia3@example.com"),
]

SHELF_CODES = {"Công nghệ thông tin": "CNTT", "Văn học": "VH", "Khoa học": "KH", "Kỹ năng sống": "KNS"}
TEXTBOOK_ISBNS = {"DEMO-0003"}  # đánh dấu một tài liệu là giáo trình để minh họa loại tài liệu

CATEGORIES = ["Công nghệ thông tin", "Văn học", "Khoa học", "Kỹ năng sống"]

AUTHORS = [
    "Robert C. Martin",
    "Andrew Hunt",
    "David Thomas",
    "Thomas H. Cormen",
    "Eric Matthes",
    "Nguyễn Nhật Ánh",
    "Vũ Trọng Phụng",
    "Tô Hoài",
    "Yuval Noah Harari",
    "Dale Carnegie",
]

# tiêu đề, ISBN (mã demo), năm, số lượng, thể loại, danh sách tác giả
BOOKS = [
    ("Clean Code", "DEMO-0001", 2008, 3, "Công nghệ thông tin", ["Robert C. Martin"]),
    ("The Pragmatic Programmer", "DEMO-0002", 1999, 2, "Công nghệ thông tin", ["Andrew Hunt", "David Thomas"]),
    ("Introduction to Algorithms", "DEMO-0003", 1990, 2, "Công nghệ thông tin", ["Thomas H. Cormen"]),
    ("Python Crash Course", "DEMO-0004", 2015, 4, "Công nghệ thông tin", ["Eric Matthes"]),
    ("Mắt biếc", "DEMO-0005", 1990, 3, "Văn học", ["Nguyễn Nhật Ánh"]),
    ("Cho tôi xin một vé đi tuổi thơ", "DEMO-0006", 2008, 3, "Văn học", ["Nguyễn Nhật Ánh"]),
    ("Số đỏ", "DEMO-0007", 1936, 2, "Văn học", ["Vũ Trọng Phụng"]),
    ("Dế Mèn phiêu lưu ký", "DEMO-0008", 1941, 3, "Văn học", ["Tô Hoài"]),
    ("Sapiens: Lược sử loài người", "DEMO-0009", 2011, 2, "Khoa học", ["Yuval Noah Harari"]),
    ("Đắc nhân tâm", "DEMO-0010", 1936, 4, "Kỹ năng sống", ["Dale Carnegie"]),
]


class Command(BaseCommand):
    help = "Tạo dữ liệu mẫu (tài khoản, sách, phiếu mượn) để trình diễn hệ thống."

    @transaction.atomic
    def handle(self, *args, **options):
        users = {}
        for username, password, role, full_name, email in USERS:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={"role": role, "full_name": full_name, "email": email},
            )
            if created:
                user.set_password(password)
                if role == "admin":
                    user.is_staff = True
                    user.is_superuser = True
                user.save()
            users[username] = user

        categories = {name: Category.objects.get_or_create(name=name)[0] for name in CATEGORIES}
        authors = {name: Author.objects.get_or_create(full_name=name)[0] for name in AUTHORS}

        books = {}
        for title, isbn, year, copies, category, author_names in BOOKS:
            book, created = Book.objects.get_or_create(
                isbn=isbn,
                defaults={
                    "title": title,
                    "publish_year": year,
                    "total_copies": copies,
                    "available_copies": copies,
                    "category": categories[category],
                    "doc_type": "textbook" if isbn in TEXTBOOK_ISBNS else "book",
                    "shelf_location": f"{SHELF_CODES[category]}-{isbn[-4:]}",
                },
            )
            if created:
                book.authors.set([authors[n] for n in author_names])
            books[isbn] = book

        if not Loan.objects.exists():
            self.create_loans(users, books)

        self.stdout.write(self.style.SUCCESS("Đã tạo dữ liệu mẫu."))
        self.stdout.write("Tài khoản demo (tên đăng nhập / mật khẩu):")
        for username, password, role, *_ in USERS:
            self.stdout.write(f"  {username:<8} / {password:<11} ({role})")

    def create_loans(self, users, books):
        today = timezone.localdate()

        # Hai phiếu đang mượn bình thường (đi qua đúng nghiệp vụ mượn sách)
        services.borrow_book(reader_id=users["docgia1"].id, book_id=books["DEMO-0001"].id)
        services.borrow_book(reader_id=users["docgia1"].id, book_id=books["DEMO-0004"].id)
        services.borrow_book(reader_id=users["docgia3"].id, book_id=books["DEMO-0001"].id)

        # Một phiếu đã quá hạn (đang mượn từ 20 ngày trước, hạn trả cách đây 6 ngày)
        Loan.objects.create(
            user=users["docgia2"],
            book=books["DEMO-0005"],
            borrowed_at=today - timedelta(days=20),
            due_date=today - timedelta(days=6),
            status=Loan.Status.OVERDUE,
        )
        Book.objects.filter(pk=books["DEMO-0005"].pk).update(available_copies=F("available_copies") - 1)

        # Một phiếu đã trả muộn 6 ngày, có tiền phạt chưa thanh toán
        late = Loan.objects.create(
            user=users["docgia3"],
            book=books["DEMO-0002"],
            borrowed_at=today - timedelta(days=30),
            due_date=today - timedelta(days=16),
            returned_at=today - timedelta(days=10),
            status=Loan.Status.RETURNED,
        )
        Fine.objects.create(loan=late, amount=Decimal("12000"), reason="Trả quá hạn 6 ngày")
