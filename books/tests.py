from datetime import timedelta
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Book, Borrowing, Category, MemberProfile


class AuthenticationAndRoleTests(TestCase):
    def setUp(self):
        self.librarian = User.objects.create_user(
            username='admin_lib',
            password='StrongPassword123!',
            is_staff=True,
        )

    def test_login_and_register_pages_load(self):
        self.assertEqual(self.client.get(reverse('login')).status_code, 200)
        self.assertEqual(self.client.get(reverse('register')).status_code, 200)

    def test_unauthenticated_dashboard_redirects_to_login(self):
        response = self.client.get(reverse('dashboard'))
        self.assertRedirects(response, f"{reverse('login')}?next={reverse('dashboard')}")

    def test_student_registration_creates_profile_and_blocks_librarian_dashboard(self):
        response = self.client.post(reverse('register'), {
            'username': 'student01',
            'first_name': 'Ana',
            'last_name': 'Reyes',
            'email': 'ana@example.com',
            'student_id': 'STU-2026-001',
            'contact_info': '09171234567',
            'password1': 'StrongPassword123!',
            'password2': 'StrongPassword123!',
        })
        self.assertRedirects(response, reverse('student_dashboard'), fetch_redirect_response=True)

        student = User.objects.get(username='student01')
        self.assertFalse(student.is_staff)
        self.assertTrue(MemberProfile.objects.filter(user=student, student_id='STU-2026-001').exists())

        # Student manually entering librarian URL must receive 403 Forbidden
        forbidden_response = self.client.get(reverse('admin_dashboard'))
        self.assertEqual(forbidden_response.status_code, 403)

    def test_librarian_can_access_admin_dashboard_and_logout(self):
        self.client.login(username='admin_lib', password='StrongPassword123!')
        response = self.client.get(reverse('admin_dashboard'))
        self.assertEqual(response.status_code, 200)

        logout_response = self.client.post(reverse('logout'))
        self.assertRedirects(logout_response, reverse('login'))

    def test_existing_api_endpoint_requires_authentication(self):
        response = self.client.get('/api/books/')
        self.assertIn(response.status_code, (401, 403))

    def test_dashboards_display_statistics(self):
        cat = Category.objects.create(name='Software Engineering')
        Book.objects.create(
            title='Clean Architecture',
            author='Robert C. Martin',
            isbn='9780134494166',
            published_year=2017,
            category=cat,
            total_copies=3,
            available_copies=3,
        )
        self.client.login(username='admin_lib', password='StrongPassword123!')
        admin_res = self.client.get(reverse('admin_dashboard'))
        self.assertEqual(admin_res.status_code, 200)
        self.assertContains(admin_res, 'Clean Architecture')
        self.assertEqual(admin_res.context['total_books'], 1)
        self.assertEqual(admin_res.context['available_copies'], 3)


class BookAndCategoryCrudTests(TestCase):
    def setUp(self):
        self.librarian = User.objects.create_user(
            username='lib_crud',
            password='StrongPassword123!',
            is_staff=True,
        )
        self.student = User.objects.create_user(
            username='stu_crud',
            password='StrongPassword123!',
            is_staff=False,
        )
        MemberProfile.objects.create(user=self.student, student_id='STU-900')
        self.category = Category.objects.create(name='Programming', description='Coding books')
        self.book = Book.objects.create(
            title='Refactoring',
            author='Martin Fowler',
            isbn='9780134757599',
            publisher='Addison-Wesley',
            published_year=2018,
            category=self.category,
            total_copies=5,
            available_copies=5,
        )

    def test_librarian_book_crud(self):
        self.client.login(username='lib_crud', password='StrongPassword123!')
        # Create
        create_res = self.client.post(reverse('book_create'), {
            'title': 'Domain-Driven Design',
            'author': 'Eric Evans',
            'isbn': '9780321125217',
            'publisher': 'Addison-Wesley',
            'published_year': 2003,
            'category': self.category.id,
            'total_copies': 3,
            'available_copies': 3,
            'description': 'Software architecture classic.',
        })
        self.assertRedirects(create_res, reverse('book_list'))
        created = Book.objects.get(isbn='9780321125217')

        # Update
        update_res = self.client.post(reverse('book_update', args=[created.pk]), {
            'title': 'Domain-Driven Design (Updated)',
            'author': 'Eric Evans',
            'isbn': '9780321125217',
            'publisher': 'Addison-Wesley',
            'published_year': 2003,
            'category': self.category.id,
            'total_copies': 4,
            'available_copies': 4,
            'description': 'Updated description.',
        })
        self.assertRedirects(update_res, reverse('book_detail', args=[created.pk]))
        created.refresh_from_db()
        self.assertEqual(created.title, 'Domain-Driven Design (Updated)')

        # Delete
        delete_res = self.client.post(reverse('book_delete', args=[created.pk]))
        self.assertRedirects(delete_res, reverse('book_list'))
        self.assertFalse(Book.objects.filter(pk=created.pk).exists())

    def test_book_validation_rejects_available_exceeding_total(self):
        self.client.login(username='lib_crud', password='StrongPassword123!')
        res = self.client.post(reverse('book_create'), {
            'title': 'Invalid Book',
            'author': 'Someone',
            'isbn': '9780132350884',
            'published_year': 2020,
            'total_copies': 2,
            'available_copies': 5,
        })
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'Available copies cannot exceed total copies.')

    def test_student_can_search_and_filter_books_but_cannot_mutate(self):
        self.client.login(username='stu_crud', password='StrongPassword123!')
        list_res = self.client.get(reverse('book_list'), {'q': 'Refactoring', 'category': self.category.id})
        self.assertEqual(list_res.status_code, 200)
        self.assertContains(list_res, 'Refactoring')

        self.assertEqual(self.client.get(reverse('book_create')).status_code, 403)
        self.assertEqual(self.client.post(reverse('book_delete', args=[self.book.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse('category_list')).status_code, 403)

    def test_librarian_category_crud(self):
        self.client.login(username='lib_crud', password='StrongPassword123!')
        res = self.client.post(reverse('category_create'), {'name': 'Databases', 'description': 'SQL & NoSQL'})
        self.assertRedirects(res, reverse('category_list'))
        cat = Category.objects.get(name='Databases')

        edit_res = self.client.post(reverse('category_update', args=[cat.pk]), {
            'name': 'Database Systems',
            'description': 'Relational & Distributed',
        })
        self.assertRedirects(edit_res, reverse('category_list'))
        cat.refresh_from_db()
        self.assertEqual(cat.name, 'Database Systems')

        del_res = self.client.post(reverse('category_delete', args=[cat.pk]))
        self.assertRedirects(del_res, reverse('category_list'))
        self.assertFalse(Category.objects.filter(pk=cat.pk).exists())


class BorrowingAndMemberTests(TestCase):
    def setUp(self):
        self.librarian = User.objects.create_user(
            username='lib_borrow',
            password='StrongPassword123!',
            is_staff=True,
        )
        self.student1 = User.objects.create_user(
            username='stu_one',
            password='StrongPassword123!',
            is_staff=False,
        )
        MemberProfile.objects.create(user=self.student1, student_id='STU-001', contact_info='09170001111')

        self.student2 = User.objects.create_user(
            username='stu_two',
            password='StrongPassword123!',
            is_staff=False,
        )
        MemberProfile.objects.create(user=self.student2, student_id='STU-002')

        self.book = Book.objects.create(
            title='Pragmatic Programmer',
            author='Andrew Hunt',
            isbn='9780135957059',
            published_year=2019,
            total_copies=1,
            available_copies=1,
        )

    def test_borrow_prevents_duplicates_and_zero_stock_and_updates_copies(self):
        self.client.login(username='stu_one', password='StrongPassword123!')
        res = self.client.post(reverse('borrow_book', args=[self.book.pk]))
        self.assertRedirects(res, reverse('book_detail', args=[self.book.pk]))

        self.book.refresh_from_db()
        self.assertEqual(self.book.available_copies, 0)
        borrowing = Borrowing.objects.get(member=self.student1, book=self.book)
        self.assertEqual(borrowing.status, Borrowing.STATUS_BORROWED)

        # Duplicate borrow rejected
        self.client.post(reverse('borrow_book', args=[self.book.pk]))
        self.assertEqual(Borrowing.objects.filter(member=self.student1, book=self.book).count(), 1)

        # Second student cannot borrow when available_copies == 0
        self.client.login(username='stu_two', password='StrongPassword123!')
        self.client.post(reverse('borrow_book', args=[self.book.pk]))
        self.assertFalse(Borrowing.objects.filter(member=self.student2, book=self.book).exists())

    def test_return_request_and_librarian_return_processing(self):
        borrowing = Borrowing.create_borrowing(member=self.student1, book=self.book)

        # Other student gets 403 trying to request return
        self.client.login(username='stu_two', password='StrongPassword123!')
        self.assertEqual(self.client.post(reverse('request_return', args=[borrowing.pk])).status_code, 403)

        # Owner requests return
        self.client.login(username='stu_one', password='StrongPassword123!')
        req_res = self.client.post(reverse('request_return', args=[borrowing.pk]))
        self.assertRedirects(req_res, reverse('my_borrowings'))
        borrowing.refresh_from_db()
        self.assertEqual(borrowing.status, Borrowing.STATUS_RETURN_REQUESTED)

        # Librarian cannot delete book with active borrowing
        self.client.login(username='lib_borrow', password='StrongPassword123!')
        self.client.post(reverse('book_delete', args=[self.book.pk]))
        self.assertTrue(Book.objects.filter(pk=self.book.pk).exists())

        # Librarian processes return
        ret_res = self.client.post(reverse('borrowing_return', args=[borrowing.pk]))
        self.assertRedirects(ret_res, reverse('borrowing_list'))
        borrowing.refresh_from_db()
        self.book.refresh_from_db()
        self.assertEqual(borrowing.status, Borrowing.STATUS_RETURNED)
        self.assertIsNotNone(borrowing.return_date)
        self.assertEqual(self.book.available_copies, 1)

    def test_overdue_sync_and_member_views_and_restrictions(self):
        past_due = timezone.localdate() - timedelta(days=3)
        borrowing = Borrowing.create_borrowing(
            member=self.student1,
            book=self.book,
            borrow_date=past_due - timedelta(days=14),
            due_date=past_due,
        )

        self.client.login(username='stu_one', password='StrongPassword123!')
        self.assertEqual(self.client.get(reverse('borrowing_list')).status_code, 403)
        self.assertEqual(self.client.get(reverse('member_list')).status_code, 403)

        # Accessing my_borrowings syncs overdue status
        history_res = self.client.get(reverse('my_borrowings'))
        self.assertEqual(history_res.status_code, 200)
        borrowing.refresh_from_db()
        self.assertEqual(borrowing.status, Borrowing.STATUS_OVERDUE)

        self.client.login(username='lib_borrow', password='StrongPassword123!')
        self.assertEqual(self.client.get(reverse('member_list')).status_code, 200)
        detail_res = self.client.get(reverse('member_detail', args=[self.student1.pk]))
        self.assertEqual(detail_res.status_code, 200)
        self.assertContains(detail_res, 'STU-001')


class ApiIntegrationTests(TestCase):
    def setUp(self):
        self.api_client = APIClient()
        self.librarian = User.objects.create_user(
            username='api_lib',
            password='StrongPassword123!',
            is_staff=True,
        )
        self.student = User.objects.create_user(
            username='api_stu',
            password='StrongPassword123!',
            is_staff=False,
        )
        MemberProfile.objects.create(user=self.student, student_id='STU-API-1')
        self.category = Category.objects.create(name='Systems')
        self.book = Book.objects.create(
            title='Operating Systems',
            author='Silberschatz',
            isbn='9781119800361',
            published_year=2018,
            category=self.category,
            total_copies=2,
            available_copies=2,
        )

    def _obtain_token(self, username, password):
        res = self.api_client.post('/api/token-auth/', {'username': username, 'password': password}, format='json')
        self.assertEqual(res.status_code, 200)
        return res.json()['token']

    def test_token_auth_and_book_permissions(self):
        # Unauthenticated rejected
        unauth = self.api_client.get('/api/books/')
        self.assertEqual(unauth.status_code, 401)

        # Student can GET books and availability, but cannot POST new books
        stu_token = self._obtain_token('api_stu', 'StrongPassword123!')
        self.api_client.credentials(HTTP_AUTHORIZATION=f'Token {stu_token}')

        get_res = self.api_client.get('/api/books/', {'q': 'Operating'})
        self.assertEqual(get_res.status_code, 200)
        self.assertEqual(len(get_res.json()), 1)

        avail_res = self.api_client.get(f'/api/books/{self.book.pk}/availability/')
        self.assertEqual(avail_res.status_code, 200)
        self.assertEqual(avail_res.json()['available_copies'], 2)

        post_forbidden = self.api_client.post('/api/books/', {
            'title': 'Blocked',
            'author': 'Test',
            'isbn': '9780132350884',
            'available_copies': 1,
            'published_year': 2020,
        }, format='json')
        self.assertEqual(post_forbidden.status_code, 403)

        # Librarian can POST with original 5-field payload (backward compatible)
        lib_token = self._obtain_token('api_lib', 'StrongPassword123!')
        self.api_client.credentials(HTTP_AUTHORIZATION=f'Token {lib_token}')

        create_res = self.api_client.post('/api/books/', {
            'title': 'Computer Networks',
            'author': 'Tanenbaum',
            'isbn': '9780132126953',
            'available_copies': 3,
            'published_year': 2011,
        }, format='json')
        self.assertEqual(create_res.status_code, 201)
        self.assertEqual(create_res.json()['total_copies'], 3)

    def test_api_borrowing_and_return_flow(self):
        stu_token = self._obtain_token('api_stu', 'StrongPassword123!')
        self.api_client.credentials(HTTP_AUTHORIZATION=f'Token {stu_token}')

        borrow_res = self.api_client.post('/api/borrowings/', {'book': self.book.pk}, format='json')
        self.assertEqual(borrow_res.status_code, 201)
        borrowing_id = borrow_res.json()['id']

        self.book.refresh_from_db()
        self.assertEqual(self.book.available_copies, 1)

        # Student cannot mark returned directly via API
        self.assertEqual(self.api_client.post(f'/api/borrowings/{borrowing_id}/return/').status_code, 403)

        # Librarian marks returned via API
        lib_token = self._obtain_token('api_lib', 'StrongPassword123!')
        self.api_client.credentials(HTTP_AUTHORIZATION=f'Token {lib_token}')
        ret_res = self.api_client.post(f'/api/borrowings/{borrowing_id}/return/')
        self.assertEqual(ret_res.status_code, 200)
        self.assertEqual(ret_res.json()['status'], Borrowing.STATUS_RETURNED)

        self.book.refresh_from_db()
        self.assertEqual(self.book.available_copies, 2)

    def test_session_auth_ajax_endpoints_and_csrf_protection(self):
        # Browser session login (used by JavaScript fetch() calls)
        self.client.login(username='api_stu', password='StrongPassword123!')

        # Fetch live search & filter JSON
        search_res = self.client.get('/api/books/', {'q': 'Operating', 'available': '1'})
        self.assertEqual(search_res.status_code, 200)
        self.assertEqual(search_res.json()[0]['title'], 'Operating Systems')

        # Fetch live availability JSON
        avail_res = self.client.get(f'/api/books/{self.book.pk}/availability/')
        self.assertEqual(avail_res.status_code, 200)
        self.assertTrue(avail_res.json()['is_available'])

        # CSRF enforcement when enforce_csrf_checks=True on session POST without token
        csrf_client = self.client_class(enforce_csrf_checks=True)
        csrf_client.login(username='api_stu', password='StrongPassword123!')
        no_csrf_res = csrf_client.post(
            '/api/borrowings/',
            data='{"book": ' + str(self.book.pk) + '}',
            content_type='application/json',
        )
        self.assertEqual(no_csrf_res.status_code, 403)


class SecurityAndValidationTests(TestCase):
    def setUp(self):
        self.librarian = User.objects.create_user(
            username='sec_lib',
            password='StrongPassword123!',
            is_staff=True,
        )
        self.student = User.objects.create_user(
            username='sec_stu',
            password='StrongPassword123!',
            is_staff=False,
        )
        MemberProfile.objects.create(user=self.student, student_id='STU-SEC-1')
        self.category = Category.objects.create(name='Security')
        self.book = Book.objects.create(
            title='Web Security',
            author='Alice',
            isbn='9781491950357',
            published_year=2021,
            category=self.category,
            total_copies=2,
            available_copies=2,
        )
        self.borrowing = Borrowing.create_borrowing(member=self.student, book=self.book)

    def test_student_blocked_from_all_librarian_routes(self):
        self.client.login(username='sec_stu', password='StrongPassword123!')
        librarian_get_urls = [
            reverse('admin_dashboard'),
            reverse('book_create'),
            reverse('book_update', args=[self.book.pk]),
            reverse('category_list'),
            reverse('category_create'),
            reverse('category_update', args=[self.category.pk]),
            reverse('borrowing_list'),
            reverse('borrowing_create'),
            reverse('borrowing_update', args=[self.borrowing.pk]),
            reverse('member_list'),
            reverse('member_detail', args=[self.student.pk]),
        ]
        for url in librarian_get_urls:
            self.assertEqual(self.client.get(url).status_code, 403, f'Expected 403 for {url}')

        librarian_post_urls = [
            reverse('book_delete', args=[self.book.pk]),
            reverse('category_delete', args=[self.category.pk]),
            reverse('borrowing_return', args=[self.borrowing.pk]),
        ]
        for url in librarian_post_urls:
            self.assertEqual(self.client.post(url).status_code, 403, f'Expected 403 POST for {url}')

    def test_post_only_endpoints_reject_get_with_405(self):
        self.client.login(username='sec_lib', password='StrongPassword123!')
        for url in [
            reverse('book_delete', args=[self.book.pk]),
            reverse('category_delete', args=[self.category.pk]),
            reverse('borrowing_return', args=[self.borrowing.pk]),
            reverse('borrow_book', args=[self.book.pk]),
            reverse('request_return', args=[self.borrowing.pk]),
        ]:
            self.assertEqual(self.client.get(url).status_code, 405, f'Expected 405 GET for {url}')

    def test_cannot_reduce_total_copies_below_active_borrowings(self):
        self.client.login(username='sec_lib', password='StrongPassword123!')
        res = self.client.post(reverse('book_update', args=[self.book.pk]), {
            'title': self.book.title,
            'author': self.book.author,
            'isbn': self.book.isbn,
            'published_year': self.book.published_year,
            'category': self.category.pk,
            'total_copies': 0,
            'available_copies': 0,
        })
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'Total copies cannot be fewer than')

    def test_api_borrowing_rejects_non_integer_book_id_with_400(self):
        api_client = APIClient()
        api_client.force_authenticate(user=self.student)
        res = api_client.post('/api/borrowings/', {'book': 'not-an-id'}, format='json')
        self.assertEqual(res.status_code, 400)
