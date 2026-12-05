from django.urls import path

from .api_views import (
    BookAvailabilityAPIView,
    BookDetailAPIView,
    BookListCreateView,
    BorrowingListCreateAPIView,
    BorrowingMarkReturnedAPIView,
    BorrowingRequestReturnAPIView,
    CategoryListCreateAPIView,
)

urlpatterns = [
    path('books/', BookListCreateView.as_view(), name='book-list-create'),
    path('books/<int:pk>/', BookDetailAPIView.as_view(), name='api-book-detail'),
    path('books/<int:pk>/availability/', BookAvailabilityAPIView.as_view(), name='api-book-availability'),
    path('categories/', CategoryListCreateAPIView.as_view(), name='api-category-list-create'),
    path('borrowings/', BorrowingListCreateAPIView.as_view(), name='api-borrowing-list-create'),
    path('borrowings/<int:pk>/request-return/', BorrowingRequestReturnAPIView.as_view(), name='api-borrowing-request-return'),
    path('borrowings/<int:pk>/return/', BorrowingMarkReturnedAPIView.as_view(), name='api-borrowing-return'),
]
