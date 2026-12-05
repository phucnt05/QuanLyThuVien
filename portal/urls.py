from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views_reader as reader
from . import views_staff as staff

app_name = "portal"

urlpatterns = [
    # Cổng độc giả
    path("", reader.home, name="home"),
    path("tra-cuu/", reader.search, name="search"),
    path("sach/<int:pk>/", reader.book_detail, name="book_detail"),
    path("gioi-thieu/", reader.about, name="about"),
    path("dang-nhap/", reader.PortalLoginView.as_view(), name="login"),
    path("dang-ky/", reader.register, name="register"),
    path("dang-xuat/", LogoutView.as_view(), name="logout"),
    path("tai-khoan/", reader.account, name="account"),
    path("tai-khoan/gia-han/<int:pk>/", reader.renew, name="renew"),
    path("tai-khoan/doi-mat-khau/", reader.PortalPasswordChangeView.as_view(), name="password_change"),
    # Cổng thủ thư
    path("quan-ly/", staff.dashboard, name="staff_dashboard"),
    path("quan-ly/muon-tra/", staff.desk, name="staff_desk"),
    path("quan-ly/phieu/<int:pk>/tra/", staff.loan_return, name="staff_loan_return"),
    path("quan-ly/phieu/<int:pk>/gia-han/", staff.loan_renew, name="staff_loan_renew"),
    path("quan-ly/sach/", staff.book_list, name="staff_books"),
    path("quan-ly/sach/them/", staff.book_form, name="staff_book_create"),
    path("quan-ly/sach/<int:pk>/sua/", staff.book_form, name="staff_book_edit"),
    path("quan-ly/sach/<int:pk>/xoa/", staff.book_delete, name="staff_book_delete"),
    path("quan-ly/the-loai/", staff.taxonomy, {"kind": "the-loai"}, name="staff_the_loai"),
    path("quan-ly/the-loai/<int:pk>/xoa/", staff.taxonomy_delete, {"kind": "the-loai"}, name="staff_the_loai_delete"),
    path("quan-ly/tac-gia/", staff.taxonomy, {"kind": "tac-gia"}, name="staff_tac_gia"),
    path("quan-ly/tac-gia/<int:pk>/xoa/", staff.taxonomy_delete, {"kind": "tac-gia"}, name="staff_tac_gia_delete"),
    path("quan-ly/doc-gia/", staff.reader_list, name="staff_readers"),
    path("quan-ly/doc-gia/them/", staff.reader_create, name="staff_reader_create"),
    path("quan-ly/doc-gia/<int:pk>/", staff.reader_detail, name="staff_reader_detail"),
    path("quan-ly/doc-gia/<int:pk>/khoa/", staff.reader_toggle, name="staff_reader_toggle"),
    path("quan-ly/nguoi-dung/", staff.user_list, name="staff_users"),
    path("quan-ly/nguoi-dung/them/", staff.user_create, name="staff_user_create"),
    path("quan-ly/nguoi-dung/<int:pk>/vai-tro/", staff.user_role_edit, name="staff_user_role_edit"),
    path("quan-ly/tien-phat/", staff.fine_list, name="staff_fines"),
    path("quan-ly/tien-phat/<int:pk>/thu/", staff.fine_pay, name="staff_fine_pay"),
]
