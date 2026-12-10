from django.contrib import admin

from .models import (
    AffectationEleveOustaz,
    Eleve,
    HistoriqueNiveau,
    MemorisationCoran,
    NiveauEtude,
    Oustaz,
    Recompense,
)


@admin.register(NiveauEtude)
class NiveauEtudeAdmin(admin.ModelAdmin):
    list_display = ("ordre", "code_niveau", "libelle", "actif")
    list_editable = ("actif",)
    search_fields = ("code_niveau", "libelle")


class AffectationInline(admin.TabularInline):
    model = AffectationEleveOustaz
    extra = 0
    fields = ("oustaz", "date_debut", "date_fin", "actif", "commentaire")
    readonly_fields = fields
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False  # passer par l'application (règles métier d'affectation)


class HistoriqueNiveauInline(admin.TabularInline):
    model = HistoriqueNiveau
    extra = 0
    readonly_fields = ("ancien_niveau", "nouveau_niveau", "date_changement", "commentaire")
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


class RecompenseInline(admin.TabularInline):
    model = Recompense
    extra = 0


@admin.register(Eleve)
class EleveAdmin(admin.ModelAdmin):
    list_display = ("code_personnel", "prenom", "nom", "niveau", "date_inscription", "coran_memorise", "actif")
    list_filter = ("niveau", "coran_memorise", "actif")
    search_fields = ("code_personnel", "prenom", "nom", "contact_tuteur")
    readonly_fields = ("code_personnel", "coran_memorise", "date_memorisation_coran",
                       "date_creation", "date_modification")
    inlines = [AffectationInline, HistoriqueNiveauInline, RecompenseInline]
    date_hierarchy = "date_inscription"


@admin.register(Oustaz)
class OustazAdmin(admin.ModelAdmin):
    list_display = ("code_oustaz", "prenom", "nom", "telephone", "specialite", "date_debut", "actif")
    list_filter = ("actif",)
    search_fields = ("code_oustaz", "prenom", "nom", "email")
    readonly_fields = ("code_oustaz", "date_creation", "date_modification")


@admin.register(AffectationEleveOustaz)
class AffectationAdmin(admin.ModelAdmin):
    list_display = ("eleve", "oustaz", "date_debut", "date_fin", "actif")
    list_filter = ("actif", "oustaz")
    search_fields = ("eleve__nom", "eleve__prenom", "oustaz__nom")
    autocomplete_fields = ("eleve", "oustaz")
    readonly_fields = ("cle_affectation_active",)


@admin.register(MemorisationCoran)
class MemorisationAdmin(admin.ModelAdmin):
    list_display = ("eleve", "date_achevement", "validee_par", "date_validation")
    search_fields = ("eleve__nom", "eleve__prenom")
    autocomplete_fields = ("eleve", "validee_par")


@admin.register(Recompense)
class RecompenseAdmin(admin.ModelAdmin):
    list_display = ("eleve", "type_recompense", "mention", "date_attribution")
    list_filter = ("type_recompense",)
    search_fields = ("eleve__nom", "eleve__prenom")
    autocomplete_fields = ("eleve",)


@admin.register(HistoriqueNiveau)
class HistoriqueNiveauAdmin(admin.ModelAdmin):
    list_display = ("eleve", "ancien_niveau", "nouveau_niveau", "date_changement")
    search_fields = ("eleve__nom", "eleve__prenom")
