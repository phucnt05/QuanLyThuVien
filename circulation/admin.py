from django.contrib import admin

from .models import Fine, Loan


@admin.register(Loan)
class LoanAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "book", "borrowed_at", "due_date", "returned_at", "status", "renew_count")
    list_filter = ("status",)
    search_fields = ("user__username", "book__title")


@admin.register(Fine)
class FineAdmin(admin.ModelAdmin):
    list_display = ("id", "loan", "amount", "reason", "is_paid")
    list_filter = ("is_paid",)
