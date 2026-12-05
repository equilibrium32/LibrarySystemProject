from django.contrib import admin
from .models import Book, Borrowing, Category, MemberProfile


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'description', 'created_at')
    search_fields = ('name',)


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = (
        'title',
        'author',
        'isbn',
        'category',
        'published_year',
        'available_copies',
        'total_copies',
        'date_added',
    )
    list_filter = ('category', 'published_year')
    search_fields = ('title', 'author', 'isbn', 'publisher')


@admin.register(MemberProfile)
class MemberProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'student_id', 'contact_info', 'created_at')
    search_fields = ('user__username', 'user__first_name', 'user__last_name', 'student_id')


@admin.register(Borrowing)
class BorrowingAdmin(admin.ModelAdmin):
    list_display = ('book', 'member', 'borrow_date', 'due_date', 'return_date', 'status')
    list_filter = ('status', 'borrow_date', 'due_date')
    search_fields = ('book__title', 'book__isbn', 'member__username', 'member__member_profile__student_id')
