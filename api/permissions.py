from rest_framework.permissions import BasePermission


class IsStaffOrLender(BasePermission):
    """
    I created this permission class to enforce the RBAC boundary
    Only staff users or users flagged as lenders can see the full list.

    """

    def has_permission(self, request, view) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False
        # Staff users (is_staff=True) can always access  they are Imara employees
        if request.user.is_staff:
            return True
        # Users in the "lenders" group can also access they are lending partners
        return request.user.groups.filter(name="lenders").exists()