from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import OrganizerProfile, User


@admin.register(User)
class CustomUserAdmin(UserAdmin):  # UserAdmin handles password hashing
    list_display = ("username", "email", "role", "is_staff")
    fieldsets = UserAdmin.fieldsets + (
        ("FlexiTicket", {"fields": ("role", "phone")}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("FlexiTicket", {"fields": ("email", "role")}),
    )


@admin.register(OrganizerProfile)
class OrganizerProfileAdmin(admin.ModelAdmin):
    list_display = ("organization_name", "user", "is_approved")