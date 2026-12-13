from rest_framework.permissions import BasePermission, SAFE_METHODS


ADMIN_ONLY_ACTIONS = ("create", "destroy", "restore")


class IsAdminOrReadOnly(BasePermission):
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return bool(request.user and (request.user.is_staff or request.user.is_superuser))


class IsOwnerOrAdmin(BasePermission):
    """
    Object-level ownership permission. Admins can do anything; non-admin owners can
    access their own object. Creation, deletion and restoration are admin-only so the
    permission is enforced before serializer validation.
    """

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if getattr(view, "action", None) in ADMIN_ONLY_ACTIONS:
            return bool(request.user.is_staff or request.user.is_superuser)
        return True

    def has_object_permission(self, request, view, obj):
        if request.user.is_staff or request.user.is_superuser:
            return True
        return getattr(obj, "user_id", None) == request.user.id
