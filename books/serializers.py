from django.utils import timezone
from rest_framework import serializers

from .models import Book, Borrowing, Category


class CategorySerializer(serializers.ModelSerializer):
    """Serializer for library book categories."""

    book_count = serializers.IntegerField(source='books.count', read_only=True)

    class Meta:
        model = Category
        fields = ['id', 'name', 'description', 'book_count']


class BookSerializer(serializers.ModelSerializer):
    """Serializer for books, preserving all original fields and adding catalog metadata."""

    category_name = serializers.CharField(source='category.name', read_only=True, default='')
    is_available = serializers.BooleanField(read_only=True)
    cover_image_url = serializers.SerializerMethodField()

    class Meta:
        model = Book
        fields = [
            'id',
            'title',
            'author',
            'isbn',
            'publisher',
            'published_year',
            'category',
            'category_name',
            'description',
            'total_copies',
            'available_copies',
            'is_available',
            'cover_image_url',
            'date_added',
        ]
        read_only_fields = ['id', 'date_added', 'category_name', 'is_available', 'cover_image_url']

    def get_cover_image_url(self, obj):
        if obj.cover_image:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.cover_image.url)
            return obj.cover_image.url
        return None

    def validate_isbn(self, value):
        cleaned = value.replace('-', '').strip()
        if len(cleaned) not in (10, 13) or not cleaned.isdigit():
            raise serializers.ValidationError('ISBN must be a valid 10- or 13-digit number.')
        return cleaned

    def validate_published_year(self, value):
        current_year = timezone.now().year
        if value < 1000 or value > current_year + 1:
            raise serializers.ValidationError(f'Publication year must be between 1000 and {current_year + 1}.')
        return value

    def validate(self, attrs):
        available = attrs.get('available_copies', getattr(self.instance, 'available_copies', 1))
        total = attrs.get('total_copies', getattr(self.instance, 'total_copies', None))

        # Keep backward compatibility when older API clients omit total_copies
        if 'total_copies' not in attrs and self.instance is None:
            total = max(available, 1)
            attrs['total_copies'] = total
        elif total is None:
            total = 1

        if available > total:
            raise serializers.ValidationError({'available_copies': 'Available copies cannot exceed total copies.'})

        if self.instance is not None:
            active_count = self.instance.borrowings.filter(status__in=Borrowing.ACTIVE_STATUSES).count()
            if total < active_count:
                raise serializers.ValidationError({
                    'total_copies': f'Total copies cannot be fewer than {active_count} active borrowing(s).'
                })
        return attrs


class BorrowingSerializer(serializers.ModelSerializer):
    """Serializer for borrowing transactions."""

    book_title = serializers.CharField(source='book.title', read_only=True)
    book_isbn = serializers.CharField(source='book.isbn', read_only=True)
    member_username = serializers.CharField(source='member.username', read_only=True)
    is_overdue = serializers.BooleanField(read_only=True)

    class Meta:
        model = Borrowing
        fields = [
            'id',
            'member',
            'member_username',
            'book',
            'book_title',
            'book_isbn',
            'borrow_date',
            'due_date',
            'return_date',
            'status',
            'is_overdue',
            'created_at',
        ]
        read_only_fields = ['id', 'member_username', 'book_title', 'book_isbn', 'return_date', 'status', 'is_overdue', 'created_at']
