from django.contrib.auth.models import User
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .decorators import is_librarian
from .models import Book, Borrowing, Category
from .serializers import BookSerializer, BorrowingSerializer, CategorySerializer


class IsLibrarianOrReadOnly(permissions.BasePermission):
    """Allow authenticated users to read, and restrict writes to librarians."""

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.method in permissions.SAFE_METHODS:
            return True
        return is_librarian(request.user)


class BookListCreateView(generics.ListCreateAPIView):
    """GET /api/books/ (with optional search/filter) and POST /api/books/ (librarians)."""

    serializer_class = BookSerializer
    permission_classes = [IsLibrarianOrReadOnly]

    def get_queryset(self):
        queryset = Book.objects.select_related('category').order_by('id')
        query = self.request.query_params.get('q', '').strip()
        category_id = self.request.query_params.get('category', '').strip()
        available_only = self.request.query_params.get('available', '').strip()

        if query:
            queryset = queryset.filter(
                Q(title__icontains=query)
                | Q(author__icontains=query)
                | Q(isbn__icontains=query)
                | Q(publisher__icontains=query)
            )
        if category_id.isdigit():
            queryset = queryset.filter(category_id=int(category_id))
        if available_only in ('1', 'true', 'True'):
            queryset = queryset.filter(available_copies__gt=0)
        return queryset


class BookDetailAPIView(generics.RetrieveUpdateDestroyAPIView):
    """GET, PUT, PATCH, DELETE /api/books/<id>/."""

    queryset = Book.objects.select_related('category').all()
    serializer_class = BookSerializer
    permission_classes = [IsLibrarianOrReadOnly]

    def destroy(self, request, *args, **kwargs):
        book = self.get_object()
        if book.borrowings.filter(status__in=Borrowing.ACTIVE_STATUSES).exists():
            return Response(
                {'detail': 'Cannot delete a book that currently has active borrowings.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return super().destroy(request, *args, **kwargs)


class BookAvailabilityAPIView(APIView):
    """GET /api/books/<id>/availability/ - Return live copy availability JSON."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        book = get_object_or_404(Book, pk=pk)
        return Response(
            {
                'id': book.id,
                'title': book.title,
                'total_copies': book.total_copies,
                'available_copies': book.available_copies,
                'is_available': book.is_available,
            },
            status=status.HTTP_200_OK,
        )


class CategoryListCreateAPIView(generics.ListCreateAPIView):
    """GET /api/categories/ and POST /api/categories/ (librarians)."""

    queryset = Category.objects.all().order_by('name')
    serializer_class = CategorySerializer
    permission_classes = [IsLibrarianOrReadOnly]


class BorrowingListCreateAPIView(APIView):
    """GET /api/borrowings/ (role-scoped) and POST /api/borrowings/ (create transaction)."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        Borrowing.sync_overdue_statuses()
        queryset = Borrowing.objects.select_related('book', 'member').all()
        if not is_librarian(request.user):
            queryset = queryset.filter(member=request.user)

        status_filter = request.query_params.get('status', '').strip()
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        serializer = BorrowingSerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        raw_book_id = request.data.get('book')
        if raw_book_id in (None, '') or isinstance(raw_book_id, bool):
            return Response({'book': ['A valid book ID is required.']}, status=status.HTTP_400_BAD_REQUEST)
        try:
            book_id = int(raw_book_id)
        except (TypeError, ValueError):
            return Response({'book': ['Book ID must be an integer.']}, status=status.HTTP_400_BAD_REQUEST)

        book = get_object_or_404(Book, pk=book_id)
        target_member = request.user
        raw_member_id = request.data.get('member')
        if is_librarian(request.user) and raw_member_id not in (None, ''):
            if isinstance(raw_member_id, bool):
                return Response({'member': ['Member ID must be an integer.']}, status=status.HTTP_400_BAD_REQUEST)
            try:
                member_id = int(raw_member_id)
            except (TypeError, ValueError):
                return Response({'member': ['Member ID must be an integer.']}, status=status.HTTP_400_BAD_REQUEST)
            target_member = get_object_or_404(User, pk=member_id)

        try:
            borrowing = Borrowing.create_borrowing(member=target_member, book=book)
        except DjangoValidationError as exc:
            error_msg = '; '.join(exc.messages) if hasattr(exc, 'messages') else str(exc)
            return Response({'detail': error_msg}, status=status.HTTP_400_BAD_REQUEST)

        serializer = BorrowingSerializer(borrowing)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class BorrowingRequestReturnAPIView(APIView):
    """POST /api/borrowings/<id>/request-return/ - Student requests a book return."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        borrowing = get_object_or_404(Borrowing, pk=pk)
        if borrowing.member_id != request.user.id and not is_librarian(request.user):
            return Response({'detail': 'You cannot request return for another member.'}, status=status.HTTP_403_FORBIDDEN)

        try:
            borrowing.request_return()
        except DjangoValidationError as exc:
            error_msg = '; '.join(exc.messages) if hasattr(exc, 'messages') else str(exc)
            return Response({'detail': error_msg}, status=status.HTTP_400_BAD_REQUEST)

        return Response(BorrowingSerializer(borrowing).data, status=status.HTTP_200_OK)


class BorrowingMarkReturnedAPIView(APIView):
    """POST /api/borrowings/<id>/return/ - Librarian marks borrowing returned."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        if not is_librarian(request.user):
            return Response(
                {'detail': 'Only librarians can process book returns.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        borrowing = get_object_or_404(Borrowing, pk=pk)
        try:
            borrowing.mark_returned()
        except DjangoValidationError as exc:
            error_msg = '; '.join(exc.messages) if hasattr(exc, 'messages') else str(exc)
            return Response({'detail': error_msg}, status=status.HTTP_400_BAD_REQUEST)

        return Response(BorrowingSerializer(borrowing).data, status=status.HTTP_200_OK)
