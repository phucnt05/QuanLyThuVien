from rest_framework import serializers

from catalog.models import Book

from .models import Fine, Loan


class LoanSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    book_title = serializers.CharField(source="book.title", read_only=True)
    overdue_days = serializers.IntegerField(read_only=True)
    fine_amount = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = Loan
        fields = [
            "id",
            "user",
            "username",
            "book",
            "book_title",
            "borrowed_at",
            "due_date",
            "returned_at",
            "status",
            "renew_count",
            "overdue_days",
            "fine_amount",
        ]
        read_only_fields = fields


class LoanCreateSerializer(serializers.Serializer):
    user = serializers.IntegerField(help_text="Id độc giả")
    book = serializers.IntegerField(help_text="Id sách")


class FineSerializer(serializers.ModelSerializer):
    book_title = serializers.CharField(source="loan.book.title", read_only=True)
    username = serializers.CharField(source="loan.user.username", read_only=True)

    class Meta:
        model = Fine
        fields = ["id", "loan", "username", "book_title", "amount", "reason", "is_paid"]
        read_only_fields = fields


class TopBookSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    title = serializers.CharField()
    borrow_count = serializers.IntegerField()
