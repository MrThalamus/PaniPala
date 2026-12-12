from django.conf import settings

from .base import ApplinkClient


def get_client() -> ApplinkClient:
    """Mock or live adapter, chosen by APPLINK_MODE on every call."""
    if settings.APPLINK_MODE == "live":
        from .live import LiveApplinkClient

        return LiveApplinkClient()
    from .mock import MockApplinkClient

    return MockApplinkClient()
