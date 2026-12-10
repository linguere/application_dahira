from django import forms
from django.utils import timezone

from comptes.forms import FormulaireBootstrapMixin
from talibes.forms import DateInput

from .models import (
    Eleve,
    MemorisationCoran,
    NiveauEtude,
    Oustaz,
    Recompense,
)


class NiveauEtudeForm(FormulaireBootstrapMixin, forms.ModelForm):
    class Meta:
        model = NiveauEtude
        fields = ("code_niveau", "libelle", "description", "ordre", "actif")
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance._state.adding is False:
            self.fields["code_niveau"].disabled = True


class EleveForm(FormulaireBootstrapMixin, forms.ModelForm):
    """UC9 (inscription, inclut UC14) et UC10 (modification)."""

    oustaz_initial = forms.ModelChoiceField(
        label="Oustaz encadrant (optionnel)",
        queryset=Oustaz.objects.filter(actif=True),
        required=False,
    )

    class Meta:
        model = Eleve
        fields = (
            "prenom", "nom", "date_naissance", "lieu_naissance", "adresse",
            "identite_parents", "contact_tuteur", "date_inscription", "niveau",
        )
        widgets = {"date_naissance": DateInput(), "date_inscription": DateInput()}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["niveau"].queryset = NiveauEtude.objects.filter(actif=True)
        if not self.instance._state.adding:
            # Le niveau et l'Oustaz se modifient via leurs cas d'utilisation dédiés
            # (UC15 et UC23) afin de conserver l'historique.
            del self.fields["niveau"]
            del self.fields["oustaz_initial"]


class ChangerNiveauForm(FormulaireBootstrapMixin, forms.Form):
    """UC15 (inclut UC48 : la liste des niveaux)."""

    nouveau_niveau = forms.ModelChoiceField(queryset=NiveauEtude.objects.filter(actif=True))
    date_changement = forms.DateField(initial=timezone.localdate, widget=DateInput())
    commentaire = forms.CharField(max_length=255, required=False)

    def __init__(self, eleve, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["nouveau_niveau"].queryset = NiveauEtude.objects.filter(actif=True).exclude(pk=eleve.niveau_id)
        suivant = eleve.niveau.obtenir_niveau_suivant()
        if suivant:
            self.fields["nouveau_niveau"].initial = suivant.pk


class AffectationForm(FormulaireBootstrapMixin, forms.Form):
    """UC23 (inclut UC22 : seuls les Oustaz actifs sont proposés)."""

    oustaz = forms.ModelChoiceField(queryset=Oustaz.objects.filter(actif=True))
    date_debut = forms.DateField(label="Date de début", initial=timezone.localdate, widget=DateInput())
    commentaire = forms.CharField(max_length=255, required=False)


class TerminerAffectationForm(FormulaireBootstrapMixin, forms.Form):
    date_fin = forms.DateField(label="Date de fin", initial=timezone.localdate, widget=DateInput())
    commentaire = forms.CharField(max_length=255, required=False)


class OustazForm(FormulaireBootstrapMixin, forms.ModelForm):
    class Meta:
        model = Oustaz
        fields = ("prenom", "nom", "telephone", "email", "adresse", "specialite", "date_debut")
        widgets = {"date_debut": DateInput()}


class DesactiverOustazForm(FormulaireBootstrapMixin, forms.Form):
    date_fin = forms.DateField(label="Date de fin de service", initial=timezone.localdate, widget=DateInput())


class MemorisationForm(FormulaireBootstrapMixin, forms.ModelForm):
    """UC27 (inclut UC28 validation et UC30 création de récompense)."""

    creer_recompense = forms.BooleanField(
        label="Créer la récompense « Mémorisation Coran »", required=False, initial=True
    )
    mention = forms.CharField(label="Mention de la récompense", max_length=100, required=False)

    class Meta:
        model = MemorisationCoran
        fields = ("date_achevement", "observations", "validee_par")
        widgets = {"date_achevement": DateInput(), "observations": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, oustaz_connecte=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["date_achevement"].initial = timezone.localdate()
        self.fields["validee_par"].queryset = Oustaz.objects.filter(actif=True)
        self.fields["validee_par"].label = "Validée par (Oustaz)"
        if oustaz_connecte is not None:
            # L'Oustaz qui enregistre valide lui-même la mémorisation.
            del self.fields["validee_par"]


class ValiderMemorisationForm(FormulaireBootstrapMixin, forms.Form):
    oustaz = forms.ModelChoiceField(label="Oustaz validateur", queryset=Oustaz.objects.filter(actif=True))
    date_validation = forms.DateField(initial=timezone.localdate, widget=DateInput())


class RecompenseForm(FormulaireBootstrapMixin, forms.ModelForm):
    """UC31 : attribuer une récompense."""

    class Meta:
        model = Recompense
        fields = ("eleve", "type_recompense", "description", "mention", "date_attribution", "memorisation")
        widgets = {"date_attribution": DateInput(), "description": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["eleve"].queryset = Eleve.objects.filter(actif=True)
        self.fields["memorisation"].queryset = MemorisationCoran.objects.select_related("eleve")
        self.fields["memorisation"].required = False


class RechercheEleveForm(FormulaireBootstrapMixin, forms.Form):
    """UC13 (inclut UC38)."""

    q = forms.CharField(label="Code ou nom", required=False)
    niveau = forms.ModelChoiceField(queryset=NiveauEtude.objects.all(), required=False, empty_label="Tous les niveaux")
    oustaz = forms.ModelChoiceField(queryset=Oustaz.objects.all(), required=False, empty_label="Tous les Oustaz")
    hafiz = forms.ChoiceField(
        label="Mémorisation", required=False,
        choices=[("", "Tous"), ("oui", "Hafiz"), ("non", "Non Hafiz")],
    )
    etat = forms.ChoiceField(
        label="État", required=False,
        choices=[("actifs", "Actifs"), ("inactifs", "Inactifs"), ("tous", "Tous")],
    )
