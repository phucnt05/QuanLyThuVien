from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from catalog.models import Author, Book, Category

User = get_user_model()


class StyledFormMixin:
    """Gán class CSS cho các ô nhập để giao diện đồng nhất."""

    def _style(self):
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                continue
            css = widget.attrs.get("class", "")
            widget.attrs["class"] = (css + " input").strip()


class LoginForm(StyledFormMixin, AuthenticationForm):
    username = forms.CharField(label="Tên đăng nhập")
    password = forms.CharField(label="Mật khẩu", strip=False, widget=forms.PasswordInput)
    error_messages = {
        "invalid_login": "Tên đăng nhập hoặc mật khẩu không đúng, hoặc tài khoản đã bị khóa.",
        "inactive": "Tài khoản đã bị khóa.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()


class RegisterForm(StyledFormMixin, forms.ModelForm):
    """Đăng ký tài khoản độc giả (dùng cho cả độc giả tự đăng ký và thủ thư tạo hộ)."""

    password1 = forms.CharField(label="Mật khẩu", strip=False, widget=forms.PasswordInput)
    password2 = forms.CharField(label="Nhập lại mật khẩu", strip=False, widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = ["username", "full_name", "email"]
        labels = {"username": "Tên đăng nhập", "full_name": "Họ và tên", "email": "Email"}
        help_texts = {"username": ""}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["full_name"].required = True
        self._style()

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get("password1"), cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "Hai mật khẩu không khớp.")
        elif p1:
            candidate = User(username=cleaned.get("username", ""), email=cleaned.get("email", ""))
            try:
                validate_password(p1, candidate)
            except ValidationError as exc:
                self.add_error("password1", exc)
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
        return user


class AccountCreationForm(RegisterForm):
    class Meta(RegisterForm.Meta):
        fields = [*RegisterForm.Meta.fields, "role"]


class UserRoleForm(StyledFormMixin, forms.Form):
    role = forms.ChoiceField(label="Vai trò", choices=User.Role.choices)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()


class ProfileForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = User
        fields = ["full_name", "email"]
        labels = {"full_name": "Họ và tên", "email": "Email"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()


class SearchForm(StyledFormMixin, forms.Form):
    """Tìm kiếm cơ bản (ô q) và nâng cao (các ô còn lại)."""

    q = forms.CharField(label="Từ khóa", required=False)
    title = forms.CharField(label="Nhan đề", required=False)
    author = forms.CharField(label="Tác giả", required=False)
    isbn = forms.CharField(label="ISBN", required=False)
    publisher = forms.CharField(label="Nhà xuất bản", required=False)
    category = forms.ModelChoiceField(label="Thể loại", queryset=Category.objects.all(), required=False,
                                      empty_label="Tất cả thể loại")
    doc_type = forms.ChoiceField(label="Loại tài liệu", required=False,
                                 choices=[("", "Tất cả loại tài liệu")] + list(Book.DocType.choices))
    year_from = forms.IntegerField(label="Từ năm", required=False, min_value=1000, max_value=2100)
    year_to = forms.IntegerField(label="Đến năm", required=False, min_value=1000, max_value=2100)
    match = forms.ChoiceField(label="Kết hợp các điều kiện", required=False, initial="all",
                              choices=[("all", "Thỏa mãn tất cả (VÀ)"), ("any", "Thỏa mãn một trong các điều kiện (HOẶC)")])
    available_only = forms.BooleanField(label="Chỉ hiện sách còn trong kho", required=False)
    sort = forms.ChoiceField(label="Sắp xếp", required=False, initial="title", choices=[
        ("title", "Nhan đề A–Z"),
        ("newest", "Mới thêm gần đây"),
        ("year_desc", "Năm xuất bản mới nhất"),
        ("year_asc", "Năm xuất bản cũ nhất"),
    ])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()

    def clean(self):
        cleaned = super().clean()
        year_from, year_to = cleaned.get("year_from"), cleaned.get("year_to")
        if year_from and year_to and year_from > year_to:
            self.add_error("year_to", "Năm kết thúc phải lớn hơn hoặc bằng năm bắt đầu.")
        return cleaned


class BookForm(StyledFormMixin, forms.ModelForm):
    authors = forms.ModelMultipleChoiceField(label="Tác giả", queryset=Author.objects.all(), required=False,
                                             help_text="Giữ phím Ctrl (hoặc Cmd) để chọn nhiều tác giả.")

    class Meta:
        model = Book
        fields = ["title", "isbn", "authors", "category", "doc_type", "publisher", "publish_year",
                  "total_copies", "shelf_location", "description"]
        widgets = {"description": forms.Textarea(attrs={"rows": 5})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].empty_label = "— Chưa phân loại —"
        self.fields["total_copies"].min_value = 1
        self._style()

    def clean(self):
        cleaned = super().clean()
        total = cleaned.get("total_copies")
        if total is None:
            return cleaned
        if total < 1:
            self.add_error("total_copies", "Tổng số lượng phải từ 1 trở lên.")
            return cleaned
        if self.instance.pk:
            # Giữ nguyên số sách đang được mượn khi đổi tổng số lượng.
            borrowed = self.instance.total_copies - self.instance.available_copies
            if total < borrowed:
                self.add_error("total_copies", f"Tổng số lượng không được nhỏ hơn số sách đang được mượn ({borrowed}).")
                return cleaned
            self.instance.available_copies = total - borrowed
        else:
            self.instance.available_copies = total
        return cleaned


class CategoryForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name", "description"]
        labels = {"name": "Tên thể loại", "description": "Mô tả"}
        widgets = {"description": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()


class AuthorForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Author
        fields = ["full_name", "biography"]
        labels = {"full_name": "Họ và tên", "biography": "Tiểu sử"}
        widgets = {"biography": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()


class BorrowForm(StyledFormMixin, forms.Form):
    """Quầy mượn: nhập tên đăng nhập của độc giả và ISBN của sách."""

    reader = forms.CharField(label="Tên đăng nhập hoặc email của độc giả")
    isbn = forms.CharField(label="ISBN của sách")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()

    def clean_reader(self):
        value = self.cleaned_data["reader"].strip()
        user = (User.objects.filter(username__iexact=value).first()
                or User.objects.filter(email__iexact=value).first())
        if user is None:
            raise ValidationError("Không tìm thấy độc giả này.")
        return user

    def clean_isbn(self):
        value = self.cleaned_data["isbn"].strip()
        book = Book.objects.filter(isbn__iexact=value).first()
        if book is None:
            raise ValidationError("Không tìm thấy sách có ISBN này.")
        return book
