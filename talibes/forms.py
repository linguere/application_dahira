from django import forms

from comptes.forms import FormulaireBootstrapMixin

from .models import StatutDahira, Talibe


class DateInput(forms.DateInput):
    input_type = "date"

    def __init__(self, **kwargs):
        kwargs.setdefault("format", "%Y-%m-%d")
        super().__init__(**kwargs)


class TalibeForm(FormulaireBootstrapMixin, forms.ModelForm):
    """UC1/UC2 (inclut UC5 : choix du statut)."""

    class Meta:
        model = Talibe
        fields = ("prenom", "nom", "adresse", "telephone", "date_adhesion", "statut")
        widgets = {"date_adhesion": DateInput()}


class StatutTalibeForm(FormulaireBootstrapMixin, forms.ModelForm):
    """UC5 : affecter un statut Dahira."""

    class Meta:
        model = Talibe
        fields = ("statut",)


class RechercheTalibeForm(FormulaireBootstrapMixin, forms.Form):
    """UC4 / UC7 (inclut UC38 : filtrer par catégorie)."""

    q = forms.CharField(label="Nom, identifiant ou téléphone", required=False)
    statut = forms.ChoiceField(label="Statut", choices=[("", "Tous les statuts")] + StatutDahira.choices, required=False)
    etat = forms.ChoiceField(
        label="État",
        choices=[("actifs", "Actifs"), ("inactifs", "Inactifs"), ("tous", "Tous")],
        required=False,
    )
