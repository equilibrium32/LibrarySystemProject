# Library Management System (Django)

A full-stack academic Library Management System built with **Python Django**, **Django REST Framework**, **Bootstrap 5**, **SQLite**, and **JavaScript Fetch API**.

---

## 1. Project Description

This application digitizes day-to-day library operations for two distinct user roles—**Librarians (Administrators)** and **Students (Members)**. It integrates an existing Django REST Framework token-authenticated API (`/api/books/`, `/api/token-auth/`) with a responsive web interface, role-based access control, transaction-safe borrowing/returning workflows, and asynchronous JavaScript `fetch()` operations.

---

## 2. Objectives

- Implement a complete Django web application following the Model-View-Template (MVT) architecture.
- Enforce role-based authentication and authorization separating Librarian and Student permissions.
- Model relational library entities (`Category`, `Book`, `MemberProfile`, `Borrowing`) in SQLite with server-side validation and atomic stock updates.
- Integrate and extend an existing Django REST Framework API without breaking backward compatibility.
- Demonstrate real asynchronous client-server communication with the JavaScript Fetch API while preserving CSRF protection.
- Verify system behavior through automated Django tests, Postman API tests, and Selenium IDE browser tests.

---

## 3. Major System Features

### Admin / Librarian
- Login and logout (CSRF-protected `POST` logout).
- Librarian dashboard showing total books, total/available copies, active borrowings, registered members, overdue counts, recent borrowing transactions, and recently added books.
- Full Book CRUD (create with optional cover image upload, search/filter/paginate, view details, edit, delete with confirmation modal and active-loan protection).
- Full Category CRUD (add, view, search, paginate, edit, delete).
- View registered student members and individual member borrowing histories.
- Create borrowing transactions, filter/monitor overdue books, update due dates/statuses, and process book returns (automatically restoring `available_copies`).

### Student / Member
- Self-registration (with unique Student ID and optional contact info) and login/logout.
- Student dashboard summarizing personal active borrowings, overdue items, total transactions, and recently added books.
- Browse, search, and filter available books (both server-side and live via Fetch API).
- View detailed book information and check real-time copy availability.
- Borrow available books (prevents borrowing when `available_copies == 0` or when the student already holds an active copy).
- View borrowing history and due dates, and submit **Return Requested** notifications.

---

## 4. Technologies Used

- **Backend:** Python 3.14, Django 6.1.4, Django REST Framework 3.18.3, Pillow 13.0.0
- **Frontend:** HTML5, CSS3, Bootstrap 5.3, Bootstrap Icons, JavaScript (ES6+ Fetch API)
- **Database:** SQLite (`db.sqlite3`)
- **Testing:** Django `TestCase` / `APIClient`, Postman, Selenium IDE
- **Version Control:** Git and GitHub

---

## 5. Database Models

Defined in `books/models.py`:

| Model | Key Fields | Relationships & Rules |
| :--- | :--- | :--- |
| `Category` | `name` (unique), `description`, `created_at` | One-to-many with `Book` |
| `Book` | `title`, `author`, `isbn` (unique), `publisher`, `published_year`, `description`, `cover_image`, `total_copies`, `available_copies`, `date_added` | `ForeignKey` to `Category` (`SET_NULL`); validates `available_copies <= total_copies` and valid publication year |
| `MemberProfile` | `student_id` (unique), `contact_info`, `created_at` | `OneToOneField` to `django.contrib.auth.models.User` |
| `Borrowing` | `borrow_date`, `due_date`, `return_date`, `status` (`Borrowed`, `Returned`, `Overdue`, `Return Requested`), `created_at` | `ForeignKey` to `User` and `Book`; atomic `create_borrowing()` & `mark_returned()` update `available_copies` and block duplicate/zero-stock loans |

---

## 6. CRUD Implementation

- **Books:** `/books/`, `/books/add/`, `/books/<id>/`, `/books/<id>/edit/`, `/books/<id>/delete/`
- **Categories:** `/categories/`, `/categories/add/`, `/categories/<id>/edit/`, `/categories/<id>/delete/`
- **Borrowings:** `/borrowings/`, `/borrowings/add/`, `/borrowings/<id>/edit/`, `/borrowings/<id>/return/`, `/my-borrowings/`, `/books/<id>/borrow/`, `/borrowings/<id>/request-return/`
- **Members:** `/members/`, `/members/<id>/`

All create/update forms use Django `ModelForm` / `Form` server-side validation, and all delete/state-change actions require `POST` with CSRF tokens.

---

## 7. API Implementation

Existing endpoints preserved and extended in `books/api_views.py`, `books/serializers.py`, and `books/urls.py`:

| Endpoint | Methods | Permissions | Description |
| :--- | :--- | :--- | :--- |
| `/api/token-auth/` | `POST` | Public | Obtain DRF Auth Token |
| `/api/books/` | `GET`, `POST` | Authenticated (`GET`), Librarian (`POST`) | List/search/filter books or create a book |
| `/api/books/<id>/` | `GET`, `PUT`, `PATCH`, `DELETE` | Authenticated (`GET`), Librarian (write) | Retrieve, update, or delete a book |
| `/api/books/<id>/availability/` | `GET` | Authenticated | Return live copy availability JSON |
| `/api/categories/` | `GET`, `POST` | Authenticated (`GET`), Librarian (`POST`) | List or create categories |
| `/api/borrowings/` | `GET`, `POST` | Authenticated (role-scoped) | View borrowings or borrow a book |
| `/api/borrowings/<id>/request-return/` | `POST` | Owner / Librarian | Mark borrowing as `Return Requested` |
| `/api/borrowings/<id>/return/` | `POST` | Librarian | Mark borrowing as `Returned` and restore stock |

---

## 8. AJAX / Fetch API Implementation

Implemented in `books/static/books/js/main.js`:
1. **Live Book Search & Filter (`/books/`):** Debounced text search, category dropdown, and availability checkbox send `fetch('/api/books/?...')` requests and dynamically render table rows with loading spinners and error alerts.
2. **Live Availability Refresh (`/books/<id>/`):** Refresh button calls `fetch('/api/books/<id>/availability/')` and updates the availability badge without reloading.
3. **Async Borrow (`/books/<id>/`):** Submits a CSRF-protected `POST` to `/api/borrowings/` with `X-CSRFToken`, updates availability, and displays dynamic notifications.

---

## 9. Installation and Setup

1. **Clone the repository and enter the project folder:**
   ```bash
   git clone <your-github-repo-url>
   cd library_project
   ```

2. **Create and activate a virtual environment:**
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

3. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```

4. **Apply database migrations:**
   ```powershell
   python manage.py migrate
   ```

5. **Create a librarian (superuser) account if needed:**
   ```powershell
   python manage.py createsuperuser
   ```

6. **Run the development server:**
   ```powershell
   python manage.py runserver
   ```
   Visit `http://127.0.0.1:8000/`.

---

## 10. Automated, Postman, and Selenium IDE Testing

- **Run Django unit & API tests:**
  ```powershell
  .\venv\Scripts\python.exe manage.py test
  ```
- **Postman Collection:** Import `testing/postman_collection.json` into Postman.
- **Selenium IDE Suite:** Import `testing/library_selenium_tests.side` into Selenium IDE.
- **Full step-by-step instructions:** See `testing/TESTING_GUIDE.md`.

---

## 11. Issues Encountered and Corrections

1. **Broken copied virtual environment path:** The initial `venv` pointed to a Python path from another machine (`C:\Users\HUAWEI\...`). Recreated `venv` locally with Python 3.14 and recorded dependencies in `requirements.txt`.
2. **Existing book copy consistency during migration:** Existing record `Clean Code` had `available_copies=4` while newly added `total_copies` defaulted to `1`. Added a `RunPython` step (`sync_existing_book_total_copies`) in migration `0002` so existing rows retain `total_copies >= available_copies`.
3. **Pagination ordering warning on annotated queryset:** Adding `.annotate(book_count=Count('books'))` cleared default ordering during pagination; resolved by adding `.order_by('name')` in `category_list_view`.
4. **Backward compatibility for existing API `POST` clients:** Older clients sending only the original 5 `Book` fields without `total_copies` would fail `available_copies <= total_copies`. Updated `BookSerializer.validate()` to default `total_copies` to `max(available_copies, 1)` when omitted on creation.
5. **Non-integer ID handling in API borrowing creation:** Added explicit integer validation in `BorrowingListCreateAPIView.post()` so invalid IDs return `400 Bad Request` JSON instead of raising `ValueError`.

---

## 12. Git and GitHub Preparation

To push this project to GitHub:

```powershell
git init
git add .
git commit -m "Initial complete Django Library Management System"
git branch -M main
git remote add origin <your-github-repository-url>
git push -u origin main
```

