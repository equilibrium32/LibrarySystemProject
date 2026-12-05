function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}

function showDynamicAlert(container, message, type = 'info') {
    if (!container) return;
    container.innerHTML = '';
    const alertDiv = document.createElement('div');
    alertDiv.className = `alert alert-${type} alert-dismissible fade show`;
    alertDiv.setAttribute('role', 'alert');

    const textSpan = document.createElement('span');
    textSpan.textContent = message;
    alertDiv.appendChild(textSpan);

    const closeBtn = document.createElement('button');
    closeBtn.type = 'button';
    closeBtn.className = 'btn-close';
    closeBtn.setAttribute('data-bs-dismiss', 'alert');
    closeBtn.setAttribute('aria-label', 'Close');
    alertDiv.appendChild(closeBtn);

    container.appendChild(alertDiv);
}

document.addEventListener('DOMContentLoaded', () => {
    // 1. Reusable Bootstrap delete confirmation modal
    const deleteModal = document.getElementById('confirmDeleteModal');
    if (deleteModal) {
        deleteModal.addEventListener('show.bs.modal', (event) => {
            const trigger = event.relatedTarget;
            if (!trigger) return;
            const actionUrl = trigger.getAttribute('data-delete-url');
            const itemName = trigger.getAttribute('data-item-name') || 'this record';

            const form = deleteModal.querySelector('#confirmDeleteForm');
            const itemLabel = deleteModal.querySelector('#confirmDeleteItemName');
            if (form && actionUrl) {
                form.setAttribute('action', actionUrl);
            }
            if (itemLabel) {
                itemLabel.textContent = itemName;
            }
        });
    }

    // 2. Dynamic Book Search & Filter via Fetch API (/api/books/)
    const bookFilterForm = document.getElementById('bookFilterForm');
    const booksTable = document.getElementById('booksTable');
    const booksTableBody = document.getElementById('booksTableBody');

    if (bookFilterForm && booksTable && booksTableBody) {
        const searchInput = document.getElementById('bookSearchInput');
        const categorySelect = document.getElementById('bookCategorySelect');
        const availableCheck = document.getElementById('availableOnlyCheck');
        const loadingIndicator = document.getElementById('booksLoadingIndicator');
        const errorContainer = document.getElementById('booksFetchAlert');
        const paginationContainer = document.getElementById('booksPaginationFooter');
        const isLibrarian = booksTable.dataset.isLibrarian === 'true';

        let debounceTimer = null;

        const renderBooksTable = (books) => {
            booksTableBody.innerHTML = '';
            if (!books.length) {
                const emptyRow = document.createElement('tr');
                const emptyCell = document.createElement('td');
                emptyCell.colSpan = 7;
                emptyCell.className = 'text-center text-muted py-4';
                emptyCell.textContent = 'No books matched your search criteria.';
                emptyRow.appendChild(emptyCell);
                booksTableBody.appendChild(emptyRow);
                return;
            }

            books.forEach((book) => {
                const row = document.createElement('tr');

                // Book title + thumbnail + publisher
                const titleCell = document.createElement('td');
                const wrapper = document.createElement('div');
                wrapper.className = 'd-flex align-items-center gap-2';

                if (book.cover_image_url) {
                    const img = document.createElement('img');
                    img.src = book.cover_image_url;
                    img.alt = book.title;
                    img.className = 'book-cover-thumb';
                    wrapper.appendChild(img);
                } else {
                    const placeholder = document.createElement('div');
                    placeholder.className = 'book-cover-thumb bg-light d-flex align-items-center justify-content-center text-muted';
                    placeholder.innerHTML = '<i class="bi bi-book"></i>';
                    wrapper.appendChild(placeholder);
                }

                const textDiv = document.createElement('div');
                const link = document.createElement('a');
                link.href = `/books/${book.id}/`;
                link.className = 'fw-semibold text-decoration-none';
                link.textContent = book.title;
                textDiv.appendChild(link);

                if (book.publisher) {
                    const pubDiv = document.createElement('div');
                    pubDiv.className = 'small text-muted';
                    pubDiv.textContent = book.publisher;
                    textDiv.appendChild(pubDiv);
                }
                wrapper.appendChild(textDiv);
                titleCell.appendChild(wrapper);
                row.appendChild(titleCell);

                // Author
                const authorCell = document.createElement('td');
                authorCell.textContent = book.author;
                row.appendChild(authorCell);

                // ISBN
                const isbnCell = document.createElement('td');
                const codeEl = document.createElement('code');
                codeEl.textContent = book.isbn;
                isbnCell.appendChild(codeEl);
                row.appendChild(isbnCell);

                // Category
                const categoryCell = document.createElement('td');
                categoryCell.textContent = book.category_name || 'Uncategorized';
                row.appendChild(categoryCell);

                // Year
                const yearCell = document.createElement('td');
                yearCell.textContent = book.published_year;
                row.appendChild(yearCell);

                // Copies
                const copiesCell = document.createElement('td');
                const badge = document.createElement('span');
                badge.className = book.available_copies > 0
                    ? 'badge bg-success-subtle text-success'
                    : 'badge bg-danger-subtle text-danger';
                badge.textContent = `${book.available_copies} / ${book.total_copies}`;
                copiesCell.appendChild(badge);
                row.appendChild(copiesCell);

                // Actions
                const actionsCell = document.createElement('td');
                actionsCell.className = 'text-end text-nowrap';

                const viewBtn = document.createElement('a');
                viewBtn.href = `/books/${book.id}/`;
                viewBtn.className = 'btn btn-sm btn-outline-primary';
                viewBtn.textContent = 'View';
                actionsCell.appendChild(viewBtn);

                if (isLibrarian) {
                    const editBtn = document.createElement('a');
                    editBtn.href = `/books/${book.id}/edit/`;
                    editBtn.className = 'btn btn-sm btn-outline-secondary ms-1';
                    editBtn.textContent = 'Edit';
                    actionsCell.appendChild(editBtn);

                    const deleteBtn = document.createElement('button');
                    deleteBtn.type = 'button';
                    deleteBtn.className = 'btn btn-sm btn-outline-danger ms-1';
                    deleteBtn.setAttribute('data-bs-toggle', 'modal');
                    deleteBtn.setAttribute('data-bs-target', '#confirmDeleteModal');
                    deleteBtn.setAttribute('data-delete-url', `/books/${book.id}/delete/`);
                    deleteBtn.setAttribute('data-item-name', book.title);
                    deleteBtn.textContent = 'Delete';
                    actionsCell.appendChild(deleteBtn);
                }

                row.appendChild(actionsCell);
                booksTableBody.appendChild(row);
            });
        };

        const fetchBooks = async () => {
            const params = new URLSearchParams();
            if (searchInput && searchInput.value.trim()) {
                params.set('q', searchInput.value.trim());
            }
            if (categorySelect && categorySelect.value) {
                params.set('category', categorySelect.value);
            }
            if (availableCheck && availableCheck.checked) {
                params.set('available', '1');
            }

            if (loadingIndicator) loadingIndicator.classList.remove('d-none');
            if (errorContainer) errorContainer.innerHTML = '';

            try {
                const response = await fetch(`/api/books/?${params.toString()}`, {
                    method: 'GET',
                    headers: { Accept: 'application/json' },
                    credentials: 'same-origin',
                });

                if (!response.ok) {
                    throw new Error(`Failed to load books (HTTP ${response.status}).`);
                }

                const books = await response.json();
                renderBooksTable(books);
                if (paginationContainer) {
                    paginationContainer.classList.add('d-none');
                }
            } catch (error) {
                showDynamicAlert(errorContainer, error.message || 'Unable to fetch books right now.', 'danger');
            } finally {
                if (loadingIndicator) loadingIndicator.classList.add('d-none');
            }
        };

        if (searchInput) {
            searchInput.addEventListener('input', () => {
                clearTimeout(debounceTimer);
                debounceTimer = setTimeout(fetchBooks, 250);
            });
        }
        if (categorySelect) {
            categorySelect.addEventListener('change', fetchBooks);
        }
        if (availableCheck) {
            availableCheck.addEventListener('change', fetchBooks);
        }
    }

    // 3. Book Detail Live Availability & Async Borrow via Fetch API
    const refreshAvailBtn = document.getElementById('refreshAvailabilityBtn');
    const availabilityBadge = document.getElementById('bookAvailabilityBadge');
    const detailFetchAlert = document.getElementById('detailFetchAlert');

    if (refreshAvailBtn && availabilityBadge) {
        const bookId = refreshAvailBtn.dataset.bookId;

        const updateAvailabilityUI = (data) => {
            if (data.available_copies > 0) {
                availabilityBadge.className = 'badge fs-6 bg-success';
                availabilityBadge.textContent = `Available (${data.available_copies} of ${data.total_copies})`;
            } else {
                availabilityBadge.className = 'badge fs-6 bg-danger';
                availabilityBadge.textContent = `Unavailable (0 of ${data.total_copies})`;
            }
        };

        refreshAvailBtn.addEventListener('click', async () => {
            refreshAvailBtn.disabled = true;
            const originalHtml = refreshAvailBtn.innerHTML;
            refreshAvailBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-1"></span>Checking...';

            try {
                const response = await fetch(`/api/books/${bookId}/availability/`, {
                    method: 'GET',
                    headers: { Accept: 'application/json' },
                    credentials: 'same-origin',
                });
                if (!response.ok) {
                    throw new Error(`Could not check availability (HTTP ${response.status}).`);
                }
                const data = await response.json();
                updateAvailabilityUI(data);
                showDynamicAlert(detailFetchAlert, `Live inventory updated: ${data.available_copies} of ${data.total_copies} copies available.`, 'info');
            } catch (error) {
                showDynamicAlert(detailFetchAlert, error.message || 'Failed to check live availability.', 'danger');
            } finally {
                refreshAvailBtn.disabled = false;
                refreshAvailBtn.innerHTML = originalHtml;
            }
        });
    }

    const ajaxBorrowForm = document.getElementById('ajaxBorrowForm');
    if (ajaxBorrowForm) {
        ajaxBorrowForm.addEventListener('submit', async (event) => {
            event.preventDefault();
            const submitBtn = ajaxBorrowForm.querySelector('button[type="submit"]');
            const bookId = ajaxBorrowForm.dataset.bookId;
            const csrfInput = ajaxBorrowForm.querySelector('input[name="csrfmiddlewaretoken"]');
            const csrfToken = getCookie('csrftoken') || (csrfInput ? csrfInput.value : '');

            if (submitBtn) {
                submitBtn.disabled = true;
                submitBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-1"></span>Borrowing...';
            }

            try {
                const response = await fetch('/api/borrowings/', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRFToken': csrfToken || '',
                        Accept: 'application/json',
                    },
                    credentials: 'same-origin',
                    body: JSON.stringify({ book: Number(bookId) }),
                });

                const data = await response.json();
                if (!response.ok) {
                    throw new Error(data.detail || 'Unable to borrow this book.');
                }

                showDynamicAlert(
                    detailFetchAlert,
                    `Book borrowed successfully! Due date: ${data.due_date}.`,
                    'success',
                );

                // Refresh live availability badge
                const availRes = await fetch(`/api/books/${bookId}/availability/`, {
                    headers: { Accept: 'application/json' },
                    credentials: 'same-origin',
                });
                if (availRes.ok && availabilityBadge) {
                    const availData = await availRes.json();
                    availabilityBadge.className = availData.available_copies > 0
                        ? 'badge fs-6 bg-success'
                        : 'badge fs-6 bg-danger';
                    availabilityBadge.textContent = availData.available_copies > 0
                        ? `Available (${availData.available_copies} of ${availData.total_copies})`
                        : `Unavailable (0 of ${availData.total_copies})`;
                }

                // Replace borrow form with active status badge
                const actionsWrap = ajaxBorrowForm.parentElement;
                if (actionsWrap) {
                    actionsWrap.innerHTML = `
                        <span class="badge bg-info-subtle text-info fs-6 px-3 py-2">
                            <i class="bi bi-bookmark-check me-1"></i>You currently have this book borrowed
                        </span>
                        <a href="/my-borrowings/" class="btn btn-outline-primary btn-sm ms-2">View My Borrowings</a>
                    `;
                }
            } catch (error) {
                showDynamicAlert(detailFetchAlert, error.message || 'Borrow request failed.', 'danger');
                if (submitBtn) {
                    submitBtn.disabled = false;
                    submitBtn.innerHTML = '<i class="bi bi-journal-plus me-1"></i>Borrow Book';
                }
            }
        });
    }
});
