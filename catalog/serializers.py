from rest_framework import serializers

from .models import Author, Book, Category


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "description"]


class AuthorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Author
        fields = ["id", "full_name", "biography"]


class BookSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True, default=None)
    authors = serializers.PrimaryKeyRelatedField(queryset=Author.objects.all(), many=True, required=False)
    author_names = serializers.SlugRelatedField(source="authors", many=True, read_only=True, slug_field="full_name")

    class Meta:
        model = Book
        fields = [
            "id",
            "title",
            "isbn",
            "publish_year",
            "publisher",
            "doc_type",
            "shelf_location",
            "description",
            "total_copies",
            "available_copies",
            "category",
            "category_name",
            "authors",
            "author_names",
        ]
        extra_kwargs = {"available_copies": {"required": False}}

    def validate(self, attrs):
        instance = self.instance
        total = attrs.get("total_copies", instance.total_copies if instance else 1)

        if instance is None:
            # Thêm mới: nếu không nhập số lượng còn thì mặc định bằng tổng số lượng.
            available = attrs.get("available_copies", total)
        else:
            # Cập nhật: giữ nguyên số sách đang được mượn khi đổi tổng số lượng.
            borrowed = instance.total_copies - instance.available_copies
            available = attrs.get("available_copies", total - borrowed)
            if available < 0:
                raise serializers.ValidationError(
                    {"total_copies": "Tổng số lượng không được nhỏ hơn số sách đang được mượn."}
                )

        if available > total:
            raise serializers.ValidationError({"available_copies": "Số lượng còn không được lớn hơn tổng số lượng."})

        attrs["available_copies"] = available
        return attrs
