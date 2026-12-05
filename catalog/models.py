from django.db import models


class Category(models.Model):
    name = models.CharField("tên thể loại", max_length=100, unique=True)
    description = models.TextField("mô tả", blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "thể loại"
        verbose_name_plural = "thể loại"

    def __str__(self):
        return self.name


class Author(models.Model):
    full_name = models.CharField("họ và tên", max_length=150)
    biography = models.TextField("tiểu sử", blank=True)

    class Meta:
        ordering = ["full_name"]
        verbose_name = "tác giả"
        verbose_name_plural = "tác giả"

    def __str__(self):
        return self.full_name


class Book(models.Model):
    class DocType(models.TextChoices):
        BOOK = "book", "Sách"
        TEXTBOOK = "textbook", "Giáo trình"
        REFERENCE = "reference", "Tài liệu tham khảo"
        THESIS = "thesis", "Luận văn, luận án"
        JOURNAL = "journal", "Tạp chí"

    title = models.CharField("tiêu đề", max_length=255, db_index=True)
    isbn = models.CharField("ISBN", max_length=20, unique=True)
    publish_year = models.PositiveSmallIntegerField("năm xuất bản", null=True, blank=True)
    publisher = models.CharField("nhà xuất bản", max_length=150, blank=True)
    doc_type = models.CharField("loại tài liệu", max_length=20, choices=DocType.choices, default=DocType.BOOK)
    shelf_location = models.CharField("vị trí kệ", max_length=50, blank=True)
    description = models.TextField("tóm tắt nội dung", blank=True)
    total_copies = models.PositiveIntegerField("tổng số lượng", default=1)
    available_copies = models.PositiveIntegerField("số lượng còn", default=1)
    category = models.ForeignKey(
        Category,
        verbose_name="thể loại",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="books",
    )
    authors = models.ManyToManyField(Author, verbose_name="tác giả", related_name="books", blank=True)

    class Meta:
        ordering = ["title"]
        verbose_name = "sách"
        verbose_name_plural = "sách"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(available_copies__lte=models.F("total_copies")),
                name="book_available_lte_total",
            ),
        ]

    def __str__(self):
        return self.title
