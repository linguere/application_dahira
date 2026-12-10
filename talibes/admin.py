from django.contrib import admin

from .models import Talibe


@admin.register(Talibe)
class TalibeAdmin(admin.ModelAdmin):
    list_display = ("identifiant_unique", "prenom", "nom", "statut", "telephone", "date_adhesion", "actif")
    list_filter = ("statut", "actif")
    search_fields = ("identifiant_unique", "prenom", "nom", "telephone")
    readonly_fields = ("identifiant_unique", "date_creation", "date_modification")
    actions = ["desactiver"]

    @admin.action(description="Désactiver les talibés sélectionnés")
    def desactiver(self, request, queryset):
        for talibe in queryset:
            talibe.desactiver()
