from rest_framework.permissions import BasePermission


class _HasRole(BasePermission):
    role = ""

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_active and getattr(user, "role", None) == self.role)


class IsFarmer(_HasRole):
    role = "farmer"


class IsOwner(_HasRole):
    role = "owner"


class IsAdminRole(_HasRole):
    role = "admin"


class IsFarmerOrOwner(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_active and user.role in ("farmer", "owner"))
