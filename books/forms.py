from datetime import timedelta
from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User
from django.db import transaction
from django.utils import timezone

from .models import Book, Borrowing, Category, MemberProfile


class LibraryLoginForm(AuthenticationForm):
    """Bootstrap-styled login form."""

    username = forms.CharField(
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Enter username'})
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Enter password'})
    )


class StudentRegistrationForm(UserCreationForm):
    """Registration form for student/member accounts with MemberProfile fields."""

    first_name = forms.CharField(
        max_length=150,
        required=True,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'First name'}),
    )
    last_name = forms.CharField(
        max_length=150,
        required=True,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Last name'}),
    )
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'student@example.com'}),
    )
    student_id = forms.CharField(
        max_length=30,
        required=True,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. STU-2026-001'}),
    )
    contact_info = forms.CharField(
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Phone or contact info (optional)'}),
    )

    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'student_id', 'contact_info', 'password1', 'password2')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Choose a username'})
        self.fields['password1'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Create a password'})
        self.fields['password2'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Confirm password'})

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email address already exists.')
        return email

    def clean_student_id(self):
        student_id = self.cleaned_data['student_id'].strip()
        if not student_id:
            raise forms.ValidationError('Student ID is required.')
        if MemberProfile.objects.filter(student_id__iexact=student_id).exists():
            raise forms.ValidationError('This Student ID is already registered.')
        return student_id

    @transaction.atomic
    def save(self, commit=True):
        user = super().save(commit=False)
        user.first_name = self.cleaned_data['first_name'].strip()
        user.last_name = self.cleaned_data['last_name'].strip()
        user.email = self.cleaned_data['email']
        user.is_staff = False
        user.is_superuser = False
        if commit:
            user.save()
            MemberProfile.objects.create(
                user=user,
                student_id=self.cleaned_data['student_id'],
                contact_info=self.cleaned_data.get('contact_info', '').strip(),
            )
        return user


class CategoryForm(forms.ModelForm):
    """Form for creating and updating book categories."""

    class Meta:
        model = Category
        fields = ('name', 'description')
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Computer Science'}),
            'description': forms.Textarea(
                attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Short category description (optional)'}
            ),
        }

    def clean_name(self):
        name = self.cleaned_data['name'].strip()
        if not name:
            raise forms.ValidationError('Category name is required.')
        qs = Category.objects.filter(name__iexact=name)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError('A category with this name already exists.')
        return name


class BookForm(forms.ModelForm):
    """Form for adding and editing library books."""

    class Meta:
        model = Book
        fields = (
            'title',
            'author',
            'isbn',
            'publisher',
            'published_year',
            'category',
            'total_copies',
            'available_copies',
            'description',
            'cover_image',
        )
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Enter book title'}),
            'author': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Enter author name'}),
            'isbn': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '10 or 13 digit ISBN'}),
            'publisher': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Publisher (optional)'}),
            'published_year': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 2024'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'total_copies': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'available_copies': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'description': forms.Textarea(
                attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Book summary or notes (optional)'}
            ),
            'cover_image': forms.ClearableFileInput(attrs={'class': 'form-control'}),
        }

    def clean_isbn(self):
        isbn = self.cleaned_data['isbn'].replace('-', '').strip()
        if len(isbn) not in (10, 13) or not isbn.isdigit():
            raise forms.ValidationError('ISBN must be a valid 10- or 13-digit number (without letters).')
        return isbn

    def clean_published_year(self):
        year = self.cleaned_data['published_year']
        current_year = timezone.now().year
        if year < 1000 or year > current_year + 1:
            raise forms.ValidationError(f'Publication year must be between 1000 and {current_year + 1}.')
        return year

    def clean(self):
        cleaned_data = super().clean()
        total_copies = cleaned_data.get('total_copies')
        available_copies = cleaned_data.get('available_copies')
        if total_copies is not None and available_copies is not None:
            if available_copies > total_copies:
                self.add_error('available_copies', 'Available copies cannot exceed total copies.')
            if self.instance and self.instance.pk:
                active_count = self.instance.borrowings.filter(status__in=Borrowing.ACTIVE_STATUSES).count()
                if total_copies < active_count:
                    self.add_error(
                        'total_copies',
                        f'Total copies cannot be fewer than the {active_count} currently borrowed copy/copies.',
                    )
        return cleaned_data


class BorrowingCreateForm(forms.Form):
    """Librarian form to create a borrowing transaction for a member."""

    member = forms.ModelChoiceField(
        queryset=User.objects.filter(is_staff=False, is_superuser=False, is_active=True).order_by('username'),
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    book = forms.ModelChoiceField(
        queryset=Book.objects.order_by('title'),
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    borrow_date = forms.DateField(
        initial=timezone.localdate,
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
    )
    due_date = forms.DateField(
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.is_bound and 'due_date' not in self.initial:
            self.fields['due_date'].initial = timezone.localdate() + timedelta(days=14)

    def clean(self):
        cleaned_data = super().clean()
        borrow_date = cleaned_data.get('borrow_date')
        due_date = cleaned_data.get('due_date')
        member = cleaned_data.get('member')
        book = cleaned_data.get('book')

        if borrow_date and due_date and due_date < borrow_date:
            self.add_error('due_date', 'Due date cannot be earlier than borrow date.')

        if book and book.available_copies < 1:
            self.add_error('book', 'No copies of this book are currently available.')

        if member and book:
            if Borrowing.objects.filter(
                member=member,
                book=book,
                status__in=Borrowing.ACTIVE_STATUSES,
            ).exists():
                self.add_error('book', 'This member already has an active borrowing for this book.')

        return cleaned_data


class BorrowingUpdateForm(forms.ModelForm):
    """Librarian form to update due date or transaction status safely."""

    class Meta:
        model = Borrowing
        fields = ('due_date', 'status')
        widgets = {
            'due_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.status == Borrowing.STATUS_RETURNED:
            self.fields['status'].choices = [(Borrowing.STATUS_RETURNED, 'Returned')]

    def clean_due_date(self):
        due_date = self.cleaned_data['due_date']
        if self.instance and self.instance.borrow_date and due_date < self.instance.borrow_date:
            raise forms.ValidationError('Due date cannot be earlier than borrow date.')
        return due_date

    def clean_status(self):
        new_status = self.cleaned_data['status']
        if self.instance and self.instance.status == Borrowing.STATUS_RETURNED and new_status != Borrowing.STATUS_RETURNED:
            raise forms.ValidationError('A returned transaction cannot be reopened directly; create a new borrowing instead.')
        return new_status
