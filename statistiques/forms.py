from django import forms
from django.utils import timezone

from comptes.forms import FormulaireBootstrapMixin
from daara.models import NiveauEtude
from talibes.forms import DateInput
from talibes.models import StatutDahira


class PeriodeForm(FormulaireBootstrapMixin, forms.Form):
    """UC39 : filtrer par période (et UC38 : par catégorie)."""

    debut = forms.DateField(label="Du", required=False, widget=DateInput())
    fin = forms.DateField(label="Au", required=False, widget=DateInput())

    def clean(self):
        d = super().clean()
        if d.get("debut") and d.get("fin") and d["debut"] > d["fin"]:
            raise forms.ValidationError("La date de début doit précéder la date de fin.")
        return d


class MoisForm(FormulaireBootstrapMixin, forms.Form):
    mois = forms.CharField(
        label="Mois", widget=forms.TextInput(attrs={"type": "month"}),
        initial=lambda: timezone.localdate().strftime("%Y-%m"),
    )

    def clean_mois(self):
        valeur = self.cleaned_data["mois"]
        try:
            annee, mois = (int(x) for x in valeur.split("-"))
            if not 1 <= mois <= 12:
                raise ValueError
        except ValueError:
            raise forms.ValidationError("Format attendu : AAAA-MM.")
        return annee, mois


class RapportPersonnaliseForm(PeriodeForm):
    """UC42 : sélection des critères, période et données à inclure."""

    SECTIONS = [
        ("synthese", "Synthèse (indicateurs clés)"),
        ("talibes", "Talibés (adhésions sur la période)"),
        ("eleves", "Élèves (inscriptions sur la période)"),
        ("progressions", "Progressions de niveau"),
        ("affectations", "Affectations élèves-Oustaz"),
        ("memorisations", "Mémorisations du Coran"),
        ("recompenses", "Récompenses"),
        ("charge", "Charge de travail des Oustaz"),
    ]
    sections = forms.MultipleChoiceField(
        label="Données à inclure", choices=SECTIONS, widget=forms.CheckboxSelectMultiple,
        initial=["synthese", "talibes", "eleves"],
    )
    statut = forms.ChoiceField(
        label="Statut des talibés", required=False, choices=[("", "Tous")] + StatutDahira.choices
    )
    niveau = forms.ModelChoiceField(
        label="Niveau des élèves", required=False, queryset=NiveauEtude.objects.all(), empty_label="Tous"
    )
    format = forms.ChoiceField(
        label="Format", choices=[("html", "Aperçu à l'écran"), ("pdf", "PDF"), ("xlsx", "Excel")]
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["sections"].widget.attrs = {}
