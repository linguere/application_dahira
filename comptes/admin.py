from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import JournalAudit, Utilisateur


@admin.register(Utilisateur)
class UtilisateurAdmin(UserAdmin):
    list_display = ("username", "first_name", "last_name", "email", "role", "is_active", "last_login")
    list_filter = ("role", "is_active", "is_staff")
    fieldsets = UserAdmin.fieldsets + (("Rôle dans l'application", {"fields": ("role", "oustaz")}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("Rôle dans l'application", {"fields": ("role", "oustaz")}),)
    autocomplete_fields = ("oustaz",)


@admin.register(JournalAudit)
class JournalAuditAdmin(admin.ModelAdmin):
    list_display = ("date", "nom_utilisateur", "action", "type_objet", "representation", "adresse_ip")
    list_filter = ("action", "type_objet")
    search_fields = ("nom_utilisateur", "representation", "details")
    date_hierarchy = "date"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
