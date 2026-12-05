from functools import wraps
from django.contrib.auth.views import redirect_to_login
from django.shortcuts import render


def is_librarian(user):
    """Return True if the user is an authenticated staff/superuser librarian."""
    return bool(user and user.is_authenticated and (user.is_staff or user.is_superuser))


def librarian_required(view_func):
    """Restrict a view to authenticated librarians; return 403 for students."""

    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not is_librarian(request.user):
            return render(request, '403.html', status=403)
        return view_func(request, *args, **kwargs)

    return _wrapped_view
