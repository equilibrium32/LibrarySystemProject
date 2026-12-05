from datetime import timedelta
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.utils import timezone


class Category(models.Model):
    """Book category for organizing the library catalog."""

    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        verbose_name_plural = 'Categories'
        ordering = ['name']

    def __str__(self):
        return self.name


class Book(models.Model):
    """Represents a book title and its copy inventory in the library."""

    title = models.CharField(max_length=200)
    author = models.CharField(max_length=150)
    isbn = models.CharField(max_length=13, unique=True)
    publisher = models.CharField(max_length=150, blank=True, default='')
    published_year = models.IntegerField()
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='books',
    )
    description = models.TextField(blank=True, default='')
    cover_image = models.ImageField(upload_to='book_covers/', blank=True, null=True)
    total_copies = models.PositiveIntegerField(default=1)
    available_copies = models.PositiveIntegerField(default=1)
    date_added = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering = ['-date_added', 'title']

    def clean(self):
        super().clean()
        errors = {}
        current_year = timezone.now().year
        if self.published_year is not None and (self.published_year < 1000 or self.published_year > current_year + 1):
            errors['published_year'] = f'Publication year must be between 1000 and {current_year + 1}.'
        if self.total_copies is not None and self.available_copies is not None:
            if self.available_copies > self.total_copies:
                errors['available_copies'] = 'Available copies cannot exceed total copies.'
        if errors:
            raise ValidationError(errors)

    @property
    def is_available(self):
        return self.available_copies > 0

    def __str__(self):
        return f"{self.title} by {self.author}"


class MemberProfile(models.Model):
    """Stores student/member profile details linked to Django's built-in User."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='member_profile')
    student_id = models.CharField(max_length=30, unique=True)
    contact_info = models.CharField(max_length=150, blank=True, default='')
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering = ['user__username']

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} ({self.student_id})"


class Borrowing(models.Model):
    """Tracks a book borrowing and return transaction for a library member."""

    STATUS_BORROWED = 'Borrowed'
    STATUS_RETURNED = 'Returned'
    STATUS_OVERDUE = 'Overdue'
    STATUS_RETURN_REQUESTED = 'Return Requested'

    STATUS_CHOICES = [
        (STATUS_BORROWED, 'Borrowed'),
        (STATUS_RETURNED, 'Returned'),
        (STATUS_OVERDUE, 'Overdue'),
        (STATUS_RETURN_REQUESTED, 'Return Requested'),
    ]

    ACTIVE_STATUSES = (STATUS_BORROWED, STATUS_OVERDUE, STATUS_RETURN_REQUESTED)

    member = models.ForeignKey(User, on_delete=models.CASCADE, related_name='borrowings')
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name='borrowings')
    borrow_date = models.DateField(default=timezone.localdate)
    due_date = models.DateField()
    return_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_BORROWED)
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering = ['-created_at', '-id']

    def clean(self):
        super().clean()
        errors = {}
        if self.borrow_date and self.due_date and self.due_date < self.borrow_date:
            errors['due_date'] = 'Due date cannot be earlier than borrow date.'
        if self.return_date and self.borrow_date and self.return_date < self.borrow_date:
            errors['return_date'] = 'Return date cannot be earlier than borrow date.'

        if not self.pk and self.status in self.ACTIVE_STATUSES:
            if self.book_id and self.book.available_copies < 1:
                errors['book'] = 'No copies of this book are currently available.'
            if self.member_id and self.book_id:
                duplicate_exists = Borrowing.objects.filter(
                    member_id=self.member_id,
                    book_id=self.book_id,
                    status__in=self.ACTIVE_STATUSES,
                ).exists()
                if duplicate_exists:
                    errors['book'] = 'This member already has an active borrowing for this book.'

        if errors:
            raise ValidationError(errors)

    @property
    def is_overdue(self):
        return (
            self.status in self.ACTIVE_STATUSES
            and self.return_date is None
            and self.due_date < timezone.localdate()
        )

    @classmethod
    def sync_overdue_statuses(cls):
        """Automatically update Borrowed records past their due date to Overdue."""
        today = timezone.localdate()
        return cls.objects.filter(
            status=cls.STATUS_BORROWED,
            return_date__isnull=True,
            due_date__lt=today,
        ).update(status=cls.STATUS_OVERDUE)

    @classmethod
    def create_borrowing(cls, member, book, due_date=None, borrow_date=None):
        """Create a borrowing atomically and decrement the book's available copies."""
        borrow_date = borrow_date or timezone.localdate()
        due_date = due_date or (borrow_date + timedelta(days=14))

        with transaction.atomic():
            locked_book = Book.objects.select_for_update().get(pk=book.pk)
            if locked_book.available_copies < 1:
                raise ValidationError('No copies of this book are currently available.')

            duplicate_exists = cls.objects.filter(
                member=member,
                book=locked_book,
                status__in=cls.ACTIVE_STATUSES,
            ).exists()
            if duplicate_exists:
                raise ValidationError('You already have an active borrowing for this book.')

            borrowing = cls(
                member=member,
                book=locked_book,
                borrow_date=borrow_date,
                due_date=due_date,
                status=cls.STATUS_BORROWED,
            )
            borrowing.full_clean()
            borrowing.save()

            locked_book.available_copies -= 1
            locked_book.save(update_fields=['available_copies'])
            return borrowing

    def request_return(self):
        """Mark an active borrowed or overdue record as Return Requested."""
        if self.status == self.STATUS_RETURNED:
            raise ValidationError('This book has already been returned.')
        if self.status == self.STATUS_RETURN_REQUESTED:
            raise ValidationError('A return request has already been submitted for this book.')
        self.status = self.STATUS_RETURN_REQUESTED
        self.save(update_fields=['status'])

    def mark_returned(self, return_date=None):
        """Complete a return transaction atomically and restore available copies."""
        with transaction.atomic():
            locked_borrowing = Borrowing.objects.select_for_update().select_related('book').get(pk=self.pk)
            if locked_borrowing.status == self.STATUS_RETURNED:
                raise ValidationError('This borrowing record has already been marked as returned.')

            locked_book = Book.objects.select_for_update().get(pk=locked_borrowing.book_id)
            effective_return_date = return_date or timezone.localdate()
            if effective_return_date < locked_borrowing.borrow_date:
                raise ValidationError('Return date cannot be earlier than borrow date.')

            locked_borrowing.status = self.STATUS_RETURNED
            locked_borrowing.return_date = effective_return_date
            locked_borrowing.save(update_fields=['status', 'return_date'])

            if locked_book.available_copies < locked_book.total_copies:
                locked_book.available_copies += 1
                locked_book.save(update_fields=['available_copies'])

            self.status = locked_borrowing.status
            self.return_date = locked_borrowing.return_date

    def __str__(self):
        return f"{self.member.username} - {self.book.title} ({self.status})"
