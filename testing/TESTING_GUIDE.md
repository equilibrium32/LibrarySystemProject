# Testing Guide: Selenium IDE & Postman

Start the Django development server before running either test suite:

```powershell
.\venv\Scripts\python.exe manage.py runserver
```

Base URL: `http://127.0.0.1:8000`

---

## Part A: Selenium IDE Browser Testing

You can import [library_selenium_tests.side](library_selenium_tests.side) directly into the **Selenium IDE** browser extension (Chrome/Edge/Firefox), or execute each scenario manually as described below.

> **Note:** Before running Test 1, update `YOUR_LIBRARIAN_PASSWORD` in Test 1 with your local `librarian` password (or create a test librarian account via `manage.py createsuperuser`).

### Scenario 1: User Login and Logout
- **Steps**:
  1. Open `/login/`.
  2. Type the librarian username into `#id_username` and password into `#id_password`.
  3. Click **Sign In** (`button[type='submit']`).
  4. Verify the topbar heading displays `Librarian Dashboard`.
  5. Click **Logout** (`form[action='/logout/'] button[type='submit']`).
- **Expected Result**: User is logged in and redirected to `/dashboard/librarian/`, then logged out via CSRF-protected `POST` and returned to `/login/`.

### Scenario 2: Adding a New Book
- **Steps** *(while logged in as Librarian)*:
  1. Navigate to `/books/` and click **Add New Book** (`/books/add/`).
  2. Fill in Title (`Selenium Test Book`), Author (`Jane Doe`), ISBN (`9780131103627`), Publisher (`Prentice Hall`), Publication Year (`2020`), Total Copies (`4`), Available Copies (`4`).
  3. Click **Add Book**.
- **Expected Result**: Redirects to `/books/` and shows a green success notification containing `"Selenium Test Book"`.

### Scenario 3: Viewing Existing Books
- **Steps**:
  1. Open `/books/`.
  2. Verify `#booksTable` is visible.
  3. Type `Selenium Test Book` into `#bookSearchInput` (triggers live Fetch API search against `/api/books/?q=...`).
- **Expected Result**: `#booksTableBody` dynamically displays the matching book row without refreshing the page.

### Scenario 4: Updating a Book
- **Steps**:
  1. Open `/books/?q=Selenium+Test+Book`.
  2. Click **Edit** on the matching book row.
  3. Change Title to `Selenium Test Book Updated` and click **Save Changes**.
- **Expected Result**: Redirects to the book detail page (`/books/<id>/`) displaying the updated title `Selenium Test Book Updated` and a success alert.

### Scenario 5: Deleting a Book
- **Steps**:
  1. Open `/books/?q=Selenium+Test+Book+Updated`.
  2. Click **Delete** on the matching book row to open `#confirmDeleteModal`.
  3. Click **Delete** inside the confirmation modal.
- **Expected Result**: Submits a `POST` to `/books/<id>/delete/`, deletes the record, redirects to `/books/`, and shows a success alert (`has been deleted`).

---

## Part B: Postman API Testing

Import [postman_collection.json](postman_collection.json) into Postman, then set the collection variables (`librarian_password`, `student_username`, `student_password`) in the **Variables** tab.

### Test 1: Unauthorized Access Check (`GET /api/books/`)
- **Method & URL**: `GET http://127.0.0.1:8000/api/books/` (with no `Authorization` header).
- **Expected Result**: HTTP `401 Unauthorized` and JSON `{"detail": "Authentication credentials were not provided."}`.

### Test 2: Obtain Authentication Token (`POST /api/token-auth/`)
- **Method & URL**: `POST http://127.0.0.1:8000/api/token-auth/`
- **Body (JSON)**: `{"username": "librarian", "password": "<your-password>"}`
- **Expected Result**: HTTP `200 OK` and JSON `{"token": "..."}`. (The Postman test script automatically saves this into `{{librarian_token}}`.)

### Test 3: Authenticated GET Request (`GET /api/books/`)
- **Method & URL**: `GET http://127.0.0.1:8000/api/books/`
- **Header**: `Authorization: Token {{librarian_token}}`
- **Expected Result**: HTTP `200 OK` and a JSON array of book objects containing `id`, `title`, `author`, `isbn`, `available_copies`, `total_copies`, `published_year`, etc.

### Test 4: Librarian POST Request (`POST /api/books/`)
- **Method & URL**: `POST http://127.0.0.1:8000/api/books/`
- **Headers**: `Authorization: Token {{librarian_token}}`, `Content-Type: application/json`
- **Body (JSON)**:
  ```json
  {
    "title": "Designing Data-Intensive Applications",
    "author": "Martin Kleppmann",
    "isbn": "9781449373320",
    "publisher": "O'Reilly Media",
    "published_year": 2017,
    "total_copies": 3,
    "available_copies": 3
  }
  ```
- **Expected Result**: HTTP `201 Created` and JSON containing the newly created book `id` and fields.

### Test 5: Live Availability GET Request (`GET /api/books/<id>/availability/`)
- **Method & URL**: `GET http://127.0.0.1:8000/api/books/{{book_id}}/availability/`
- **Header**: `Authorization: Token {{librarian_token}}`
- **Expected Result**: HTTP `200 OK` and JSON with `id`, `title`, `total_copies`, `available_copies`, and `is_available`.

### Test 6: Student Unauthorized Write Test (`POST /api/books/`)
- **Method & URL**: `POST http://127.0.0.1:8000/api/books/`
- **Header**: `Authorization: Token {{student_token}}` (obtained via `/api/token-auth/` with a student account).
- **Expected Result**: HTTP `403 Forbidden`, confirming students cannot create books through the API.
