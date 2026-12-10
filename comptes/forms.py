from django import forms
from django.contrib.auth import password_validation
from django.contrib.auth.forms import UserCreationForm

from .models import Role, Utilisateur


class FormulaireBootstrapMixin:
    """Ajoute les classes Bootstrap aux widgets."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for champ in self.fields.values():
            widget = champ.widget
            if isinstance(widget, (forms.CheckboxInput,)):
                widget.attrs.setdefault("class", "form-check-input")
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                widget.attrs.setdefault("class", "form-select")
            else:
                widget.attrs.setdefault("class", "form-control")


class _RoleOustazMixin:
    def clean(self):
        donnees = super().clean()
        role = donnees.get("role")
        oustaz = donnees.get("oustaz")
        if role == Role.OUSTAZ and not oustaz:
            self.add_error("oustaz", "Un utilisateur de rôle Oustaz doit être lié à une fiche Oustaz.")
        if role != Role.OUSTAZ:
            donnees["oustaz"] = None
        return donnees


class UtilisateurCreationForm(FormulaireBootstrapMixin, _RoleOustazMixin, UserCreationForm):
    class Meta:
        model = Utilisateur
        fields = ("username", "first_name", "last_name", "email", "role", "oustaz")


class UtilisateurModificationForm(FormulaireBootstrapMixin, _RoleOustazMixin, forms.ModelForm):
    class Meta:
        model = Utilisateur
        fields = ("username", "first_name", "last_name", "email", "role", "oustaz", "is_active")
        labels = {"is_active": "Compte actif"}


class RoleForm(FormulaireBootstrapMixin, _RoleOustazMixin, forms.ModelForm):
    """UC50 : attribuer un rôle."""

    class Meta:
        model = Utilisateur
        fields = ("role", "oustaz")


class DefinirMotDePasseForm(FormulaireBootstrapMixin, forms.Form):
    nouveau_mot_de_passe = forms.CharField(label="Nouveau mot de passe", widget=forms.PasswordInput)
    confirmation = forms.CharField(label="Confirmation", widget=forms.PasswordInput)

    def __init__(self, utilisateur, *args, **kwargs):
        self.utilisateur = utilisateur
        super().__init__(*args, **kwargs)

    def clean(self):
        donnees = super().clean()
        mdp, conf = donnees.get("nouveau_mot_de_passe"), donnees.get("confirmation")
        if mdp and conf and mdp != conf:
            self.add_error("confirmation", "Les deux mots de passe ne correspondent pas.")
        if mdp:
            password_validation.validate_password(mdp, self.utilisateur)
        return donnees

    def save(self):
        self.utilisateur.set_password(self.cleaned_data["nouveau_mot_de_passe"])
        self.utilisateur.save(update_fields=["password"])
        return self.utilisateur


class RestaurationForm(FormulaireBootstrapMixin, forms.Form):
    fichier = forms.FileField(label="Fichier de sauvegarde (.json)")
    confirmation = forms.BooleanField(
        label="Je confirme vouloir restaurer cette sauvegarde (les données existantes "
        "portant les mêmes identifiants seront remplacées).",
    )
