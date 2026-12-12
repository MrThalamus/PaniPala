from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone

LAST_SEEN_EVERY = timedelta(minutes=5)


class LastSeenMiddleware:
    """Update User.last_seen_at at most once per 5 minutes.

    Runs after the view: DRF authenticates JWT inside the view and copies the user onto the Django request.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated and hasattr(user, "last_seen_at"):
            now = timezone.now()
            if user.last_seen_at is None or now - user.last_seen_at >= LAST_SEEN_EVERY:
                get_user_model().objects.filter(pk=user.pk).update(last_seen_at=now)
                user.last_seen_at = now
        return response
