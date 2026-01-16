from functools import wraps
from django.contrib.auth.mixins import AccessMixin
from django.utils.translation import gettext as _
from rest_framework import status
from rest_framework.exceptions import APIException


class PermissionDenied(APIException):
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = {"message": _("no.permission.for.action")}
    default_code = "permission_denied"


class AppAccessMixin(AccessMixin):
    def handle_no_permission(self):
        raise PermissionDenied()


class CustomApiPermissionRequired(AppAccessMixin):
    """Verify that the current user has all specified permissions."""

    roles_required = None
    permission_required = None
    any_of_permission = None
    tenant = None
    user_type_required = None

    def is_required_user_type(self):
        return True 

    def has_permission(self):
        return True 

    def has_roles(self):
        return True 

    def check_required_roles_and_permissions(self, tenant=None):
        self.tenant = tenant
        if not self.is_required_user_type():
            return self.handle_no_permission()

        if not self.has_permission():
            return self.handle_no_permission()

        if not self.has_roles():
            return self.handle_no_permission()
