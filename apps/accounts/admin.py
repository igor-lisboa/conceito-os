from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.core.exceptions import PermissionDenied

from .models import Membership, Organization, User


class MembershipInline(admin.TabularInline):
    model = Membership
    extra = 0


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    """Accounts without their passwords: nobody sets a password for another person (AUTH-032).

    Accounts are created by an invitation, a new company or `create_initial_admin`, which all send the link
    where the person chooses a password. So this page has no "add" and no password change.
    """

    inlines = [MembershipInline]
    fieldsets = tuple(
        (name, {**options, "fields": tuple(field for field in options["fields"] if field != "password")})
        for name, options in UserAdmin.fieldsets
    )

    def has_add_permission(self, request):
        return False

    def user_change_password(self, request, id, form_url=""):
        raise PermissionDenied


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ("name", "timezone", "created_at")
    inlines = [MembershipInline]


@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ("user", "organization", "role")
    list_filter = ("role", "organization")
