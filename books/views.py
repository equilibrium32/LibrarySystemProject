from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.views import LoginView
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .api_views import BookListCreateView  # noqa: F401 - preserved re-export
from .decorators import is_librarian, librarian_required
from .forms import (
    BookForm,
    BorrowingCreateForm,
    BorrowingUpdateForm,
    CategoryForm,
    LibraryLoginForm,
    StudentRegistrationForm,
)
from .models import Book, Borrowing, Category


def home_view(request):
    """Redirect authenticated users to their dashboard, otherwise to login."""
    if request.user.is_authenticated:
        return redirect('dashboard')
    return redirect('login')


class CustomLoginView(LoginView):
    """Login view supporting both librarians and student members."""

    template_name = 'registration/login.html'
    authentication_form = LibraryLoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        messages.success(self.request, f'Welcome back, {form.get_user().username}!')
        return super().form_valid(form)


def register_view(request):
    """Register a new student/member account."""
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        form = StudentRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, 'Account created successfully! Welcome to the Library Management System.')
            return redirect('student_dashboard')
        messages.error(request, 'Please correct the errors below to complete registration.')
    else:
        form = StudentRegistrationForm()

    return render(request, 'registration/register.html', {'form': form})


@login_required
def dashboard_view(request):
    """Route authenticated users to the appropriate role-based dashboard."""
    if is_librarian(request.user):
        return redirect('admin_dashboard')
    return redirect('student_dashboard')


@librarian_required
def admin_dashboard_view(request):
    """Librarian/admin dashboard with live library statistics."""
    Borrowing.sync_overdue_statuses()
    copy_totals = Book.objects.aggregate(
        total_copies=Sum('total_copies'),
        available_copies=Sum('available_copies'),
    )
    context = {
        'total_books': Book.objects.count(),
        'total_copies': copy_totals['total_copies'] or 0,
        'available_copies': copy_totals['available_copies'] or 0,
        'available_titles': Book.objects.filter(available_copies__gt=0).count(),
        'borrowed_books': Borrowing.objects.filter(status__in=Borrowing.ACTIVE_STATUSES).count(),
        'registered_members': User.objects.filter(is_staff=False, is_superuser=False).count(),
        'overdue_books': Borrowing.objects.filter(status=Borrowing.STATUS_OVERDUE).count(),
        'recent_borrowings': Borrowing.objects.select_related('member', 'book').all()[:6],
        'recent_books': Book.objects.select_related('category').order_by('-date_added')[:6],
    }
    return render(request, 'dashboard/admin_dashboard.html', context)


@login_required
def student_dashboard_view(request):
    """Student/member dashboard with catalog overview and personal borrowing summary."""
    if is_librarian(request.user):
        return redirect('admin_dashboard')

    Borrowing.sync_overdue_statuses()
    copy_totals = Book.objects.aggregate(
        total_copies=Sum('total_copies'),
        available_copies=Sum('available_copies'),
    )
    my_active_borrowings = Borrowing.objects.filter(
        member=request.user,
        status__in=Borrowing.ACTIVE_STATUSES,
    ).select_related('book')

    context = {
        'total_books': Book.objects.count(),
        'available_copies': copy_totals['available_copies'] or 0,
        'available_titles': Book.objects.filter(available_copies__gt=0).count(),
        'my_active_borrowings': my_active_borrowings[:6],
        'my_borrowed_count': my_active_borrowings.count(),
        'my_overdue_count': my_active_borrowings.filter(status=Borrowing.STATUS_OVERDUE).count(),
        'my_history_count': Borrowing.objects.filter(member=request.user).count(),
        'recent_books': Book.objects.select_related('category').order_by('-date_added')[:6],
    }
    return render(request, 'dashboard/student_dashboard.html', context)


# ---------------------------------------------------------------------------
# Book CRUD Views
# ---------------------------------------------------------------------------

@login_required
def book_list_view(request):
    """Display paginated books with search, category filter, and availability filter."""
    queryset = Book.objects.select_related('category').all()
    query = request.GET.get('q', '').strip()
    category_id = request.GET.get('category', '').strip()
    available_only = request.GET.get('available', '').strip()

    if query:
        queryset = queryset.filter(
            Q(title__icontains=query)
            | Q(author__icontains=query)
            | Q(isbn__icontains=query)
            | Q(publisher__icontains=query)
        )
    if category_id.isdigit():
        queryset = queryset.filter(category_id=int(category_id))
    if available_only == '1':
        queryset = queryset.filter(available_copies__gt=0)

    paginator = Paginator(queryset, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        'page_obj': page_obj,
        'categories': Category.objects.all(),
        'search_query': query,
        'selected_category': category_id,
        'available_only': available_only,
    }
    return render(request, 'books/book_list.html', context)


@login_required
def book_detail_view(request, pk):
    """Display full details for a single book."""
    book = get_object_or_404(Book.objects.select_related('category'), pk=pk)
    has_active_borrowing = Borrowing.objects.filter(
        member=request.user,
        book=book,
        status__in=Borrowing.ACTIVE_STATUSES,
    ).exists()
    context = {
        'book': book,
        'has_active_borrowing': has_active_borrowing,
    }
    return render(request, 'books/book_detail.html', context)


@librarian_required
def book_create_view(request):
    """Allow librarians to add a new book."""
    if request.method == 'POST':
        form = BookForm(request.POST, request.FILES)
        if form.is_valid():
            book = form.save()
            messages.success(request, f'Book "{book.title}" has been added.')
            return redirect('book_list')
        messages.error(request, 'Please correct the errors below.')
    else:
        form = BookForm()

    return render(request, 'books/book_form.html', {'form': form, 'is_edit': False})


@librarian_required
def book_update_view(request, pk):
    """Allow librarians to update an existing book."""
    book = get_object_or_404(Book, pk=pk)
    if request.method == 'POST':
        form = BookForm(request.POST, request.FILES, instance=book)
        if form.is_valid():
            updated_book = form.save()
            messages.success(request, f'Book "{updated_book.title}" has been updated.')
            return redirect('book_detail', pk=updated_book.pk)
        messages.error(request, 'Please correct the errors below.')
    else:
        form = BookForm(instance=book)

    return render(request, 'books/book_form.html', {'form': form, 'book': book, 'is_edit': True})


@librarian_required
@require_POST
def book_delete_view(request, pk):
    """Allow librarians to delete a book if it has no active borrowings."""
    book = get_object_or_404(Book, pk=pk)
    active_exists = book.borrowings.filter(status__in=Borrowing.ACTIVE_STATUSES).exists()
    if active_exists:
        messages.error(request, f'Cannot delete "{book.title}" while it has active borrowings.')
        return redirect('book_list')

    title = book.title
    book.delete()
    messages.success(request, f'Book "{title}" has been deleted.')
    return redirect('book_list')


# ---------------------------------------------------------------------------
# Category CRUD Views (Librarian Only)
# ---------------------------------------------------------------------------

@librarian_required
def category_list_view(request):
    """Display paginated categories with book counts and inline add form."""
    query = request.GET.get('q', '').strip()
    queryset = Category.objects.annotate(book_count=Count('books')).order_by('name')
    if query:
        queryset = queryset.filter(Q(name__icontains=query) | Q(description__icontains=query))

    paginator = Paginator(queryset, 10)
    page_obj = paginator.get_page(request.GET.get('page'))
    context = {
        'page_obj': page_obj,
        'search_query': query,
    }
    return render(request, 'categories/category_list.html', context)


@librarian_required
def category_create_view(request):
    """Create a new book category."""
    if request.method == 'POST':
        form = CategoryForm(request.POST)
        if form.is_valid():
            category = form.save()
            messages.success(request, f'Category "{category.name}" has been added.')
            return redirect('category_list')
        messages.error(request, 'Please correct the errors below.')
    else:
        form = CategoryForm()

    return render(request, 'categories/category_form.html', {'form': form, 'is_edit': False})


@librarian_required
def category_update_view(request, pk):
    """Edit an existing book category."""
    category = get_object_or_404(Category, pk=pk)
    if request.method == 'POST':
        form = CategoryForm(request.POST, instance=category)
        if form.is_valid():
            updated = form.save()
            messages.success(request, f'Category "{updated.name}" has been updated.')
            return redirect('category_list')
        messages.error(request, 'Please correct the errors below.')
    else:
        form = CategoryForm(instance=category)

    return render(request, 'categories/category_form.html', {'form': form, 'category': category, 'is_edit': True})


@librarian_required
@require_POST
def category_delete_view(request, pk):
    """Delete a category (books keep existing records with category set to None)."""
    category = get_object_or_404(Category, pk=pk)
    name = category.name
    category.delete()
    messages.success(request, f'Category "{name}" has been deleted.')
    return redirect('category_list')


# ---------------------------------------------------------------------------
# Borrowing & Return Views
# ---------------------------------------------------------------------------

@login_required
@require_POST
def borrow_book_view(request, pk):
    """Allow a student/member to borrow an available book."""
    if is_librarian(request.user):
        messages.info(request, 'Use "New Borrowing" to issue a book to a student member.')
        return redirect('borrowing_create')

    book = get_object_or_404(Book, pk=pk)
    try:
        borrowing = Borrowing.create_borrowing(member=request.user, book=book)
        messages.success(
            request,
            f'You have borrowed "{book.title}". Due date: {borrowing.due_date.strftime("%b %d, %Y")}.',
        )
    except ValidationError as exc:
        error_text = '; '.join(exc.messages) if hasattr(exc, 'messages') else str(exc)
        messages.error(request, error_text)

    return redirect('book_detail', pk=book.pk)


@login_required
def my_borrowings_view(request):
    """Display the logged-in student's current borrowings and history."""
    if is_librarian(request.user):
        return redirect('borrowing_list')

    Borrowing.sync_overdue_statuses()
    status_filter = request.GET.get('status', '').strip()
    query = request.GET.get('q', '').strip()

    queryset = Borrowing.objects.filter(member=request.user).select_related('book', 'book__category')
    if status_filter:
        queryset = queryset.filter(status=status_filter)
    if query:
        queryset = queryset.filter(Q(book__title__icontains=query) | Q(book__isbn__icontains=query))

    paginator = Paginator(queryset, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        'page_obj': page_obj,
        'status_filter': status_filter,
        'search_query': query,
        'status_choices': Borrowing.STATUS_CHOICES,
    }
    return render(request, 'borrowing/borrowing_history.html', context)


@login_required
@require_POST
def request_return_view(request, pk):
    """Allow a student to request the return of their borrowed book."""
    borrowing = get_object_or_404(Borrowing.objects.select_related('book'), pk=pk)
    if borrowing.member_id != request.user.id:
        return render(request, '403.html', status=403)

    try:
        borrowing.request_return()
        messages.success(request, f'Return requested for "{borrowing.book.title}". A librarian will process it.')
    except ValidationError as exc:
        error_text = '; '.join(exc.messages) if hasattr(exc, 'messages') else str(exc)
        messages.error(request, error_text)

    return redirect('my_borrowings')


@librarian_required
def borrowing_list_view(request):
    """Librarian view of all borrowing and overdue transactions."""
    Borrowing.sync_overdue_statuses()
    status_filter = request.GET.get('status', '').strip()
    query = request.GET.get('q', '').strip()

    queryset = Borrowing.objects.select_related('member', 'member__member_profile', 'book').all()
    if status_filter:
        queryset = queryset.filter(status=status_filter)
    if query:
        queryset = queryset.filter(
            Q(book__title__icontains=query)
            | Q(book__isbn__icontains=query)
            | Q(member__username__icontains=query)
            | Q(member__first_name__icontains=query)
            | Q(member__last_name__icontains=query)
            | Q(member__member_profile__student_id__icontains=query)
        )

    paginator = Paginator(queryset, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        'page_obj': page_obj,
        'status_filter': status_filter,
        'search_query': query,
        'status_choices': Borrowing.STATUS_CHOICES,
        'overdue_count': Borrowing.objects.filter(status=Borrowing.STATUS_OVERDUE).count(),
        'return_requested_count': Borrowing.objects.filter(status=Borrowing.STATUS_RETURN_REQUESTED).count(),
    }
    return render(request, 'borrowing/borrowing_list.html', context)


@librarian_required
def borrowing_create_view(request):
    """Allow a librarian to record a borrowing transaction for a member."""
    if request.method == 'POST':
        form = BorrowingCreateForm(request.POST)
        if form.is_valid():
            try:
                borrowing = Borrowing.create_borrowing(
                    member=form.cleaned_data['member'],
                    book=form.cleaned_data['book'],
                    borrow_date=form.cleaned_data['borrow_date'],
                    due_date=form.cleaned_data['due_date'],
                )
                messages.success(
                    request,
                    f'Borrowing recorded for {borrowing.member.username} - "{borrowing.book.title}".',
                )
                return redirect('borrowing_list')
            except ValidationError as exc:
                error_text = '; '.join(exc.messages) if hasattr(exc, 'messages') else str(exc)
                messages.error(request, error_text)
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = BorrowingCreateForm()

    return render(request, 'borrowing/borrowing_form.html', {'form': form, 'is_edit': False})


@librarian_required
def borrowing_update_view(request, pk):
    """Allow a librarian to update due date or status on a borrowing transaction."""
    borrowing = get_object_or_404(Borrowing.objects.select_related('member', 'book'), pk=pk)
    previous_status = borrowing.status

    if request.method == 'POST':
        form = BorrowingUpdateForm(request.POST, instance=borrowing)
        if form.is_valid():
            new_status = form.cleaned_data['status']
            new_due_date = form.cleaned_data['due_date']

            if new_status == Borrowing.STATUS_RETURNED and previous_status != Borrowing.STATUS_RETURNED:
                borrowing.due_date = new_due_date
                borrowing.save(update_fields=['due_date'])
                try:
                    borrowing.mark_returned()
                    messages.success(request, f'"{borrowing.book.title}" marked as returned.')
                except ValidationError as exc:
                    error_text = '; '.join(exc.messages) if hasattr(exc, 'messages') else str(exc)
                    messages.error(request, error_text)
            else:
                updated = form.save()
                messages.success(request, f'Borrowing #{updated.pk} updated.')
            return redirect('borrowing_list')
        messages.error(request, 'Please correct the errors below.')
    else:
        form = BorrowingUpdateForm(instance=borrowing)

    return render(
        request,
        'borrowing/borrowing_form.html',
        {'form': form, 'borrowing': borrowing, 'is_edit': True},
    )


@librarian_required
@require_POST
def borrowing_return_view(request, pk):
    """Allow a librarian to process a book return and restore available copies."""
    borrowing = get_object_or_404(Borrowing.objects.select_related('book', 'member'), pk=pk)
    try:
        borrowing.mark_returned()
        messages.success(
            request,
            f'Book "{borrowing.book.title}" returned by {borrowing.member.username}. Available copies updated.',
        )
    except ValidationError as exc:
        error_text = '; '.join(exc.messages) if hasattr(exc, 'messages') else str(exc)
        messages.error(request, error_text)

    return redirect('borrowing_list')


# ---------------------------------------------------------------------------
# Member Management Views (Librarian Only)
# ---------------------------------------------------------------------------

@librarian_required
def member_list_view(request):
    """List all registered student/member users with search and pagination."""
    query = request.GET.get('q', '').strip()
    queryset = (
        User.objects.filter(is_staff=False, is_superuser=False)
        .select_related('member_profile')
        .annotate(
            active_borrowings=Count(
                'borrowings',
                filter=Q(borrowings__status__in=Borrowing.ACTIVE_STATUSES),
            ),
            total_borrowings=Count('borrowings'),
        )
        .order_by('username')
    )

    if query:
        queryset = queryset.filter(
            Q(username__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
            | Q(email__icontains=query)
            | Q(member_profile__student_id__icontains=query)
        )

    paginator = Paginator(queryset, 10)
    page_obj = paginator.get_page(request.GET.get('page'))
    context = {
        'page_obj': page_obj,
        'search_query': query,
    }
    return render(request, 'members/member_list.html', context)


@librarian_required
def member_detail_view(request, pk):
    """Display an individual student/member's profile and borrowing history."""
    Borrowing.sync_overdue_statuses()
    member = get_object_or_404(
        User.objects.select_related('member_profile'),
        pk=pk,
        is_staff=False,
        is_superuser=False,
    )
    borrowings = Borrowing.objects.filter(member=member).select_related('book').all()
    context = {
        'member': member,
        'borrowings': borrowings,
        'active_count': borrowings.filter(status__in=Borrowing.ACTIVE_STATUSES).count(),
        'returned_count': borrowings.filter(status=Borrowing.STATUS_RETURNED).count(),
        'overdue_count': borrowings.filter(status=Borrowing.STATUS_OVERDUE).count(),
    }
    return render(request, 'members/member_detail.html', context)
