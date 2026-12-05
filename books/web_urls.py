from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

urlpatterns = [
    path('', views.home_view, name='home'),
    path('login/', views.CustomLoginView.as_view(), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('register/', views.register_view, name='register'),
    path('dashboard/', views.dashboard_view, name='dashboard'),
    path('dashboard/librarian/', views.admin_dashboard_view, name='admin_dashboard'),
    path('dashboard/student/', views.student_dashboard_view, name='student_dashboard'),

    # Book CRUD
    path('books/', views.book_list_view, name='book_list'),
    path('books/add/', views.book_create_view, name='book_create'),
    path('books/<int:pk>/', views.book_detail_view, name='book_detail'),
    path('books/<int:pk>/edit/', views.book_update_view, name='book_update'),
    path('books/<int:pk>/delete/', views.book_delete_view, name='book_delete'),
    path('books/<int:pk>/borrow/', views.borrow_book_view, name='borrow_book'),

    # Category CRUD
    path('categories/', views.category_list_view, name='category_list'),
    path('categories/add/', views.category_create_view, name='category_create'),
    path('categories/<int:pk>/edit/', views.category_update_view, name='category_update'),
    path('categories/<int:pk>/delete/', views.category_delete_view, name='category_delete'),

    # Borrowing & Return Management
    path('my-borrowings/', views.my_borrowings_view, name='my_borrowings'),
    path('borrowings/', views.borrowing_list_view, name='borrowing_list'),
    path('borrowings/add/', views.borrowing_create_view, name='borrowing_create'),
    path('borrowings/<int:pk>/edit/', views.borrowing_update_view, name='borrowing_update'),
    path('borrowings/<int:pk>/return/', views.borrowing_return_view, name='borrowing_return'),
    path('borrowings/<int:pk>/request-return/', views.request_return_view, name='request_return'),

    # Member Management
    path('members/', views.member_list_view, name='member_list'),
    path('members/<int:pk>/', views.member_detail_view, name='member_detail'),
]
