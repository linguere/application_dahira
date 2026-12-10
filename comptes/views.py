import tempfile
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import logout, views as auth_views
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views import View
from django.views.generic import CreateView, ListView, UpdateView

from .audit import journaliser
from .forms import (
    DefinirMotDePasseForm,
    RestaurationForm,
    RoleForm,
    UtilisateurCreationForm,
    UtilisateurModificationForm,
)
from .models import JournalAudit, Role, Utilisateur
from .permissions import ADMIN, RoleRequisMixin
from . import sauvegardes


# ---------------------------------------------------------------------------
# Authentification (UC55 à UC58)
# ---------------------------------------------------------------------------
class ConnexionView(auth_views.LoginView):
    """UC55 : se connecter, puis redirection vers le tableau de bord selon le rôle."""

    template_name = "registration/connexion.html"
    redirect_authenticated_user = True

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        for champ in form.fields.values():
            champ.widget.attrs["class"] = "form-control"
        return form

    def get_default_redirect_url(self):
        if self.request.user.est_oustaz:
            return reverse("daara:mes_eleves")
        return reverse("statistiques:dashboard")


class ChangementMotDePasseView(auth_views.PasswordChangeView):
    """UC57 : changer son mot de passe, puis déconnexion automatique."""

    template_name = "formulaire.html"
    extra_context = {"titre": "Changer mon mot de passe"}

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        for champ in form.fields.values():
            champ.widget.attrs["class"] = "form-control"
        return form

    def form_valid(self, form):
        form.save()
        journaliser(JournalAudit.Action.MODIFICATION, self.request.user, "Changement de mot de passe")
        logout(self.request)
        messages.success(self.request, "Mot de passe modifié. Veuillez vous reconnecter.")
        return redirect(settings.LOGIN_URL)


class _ResetMixin:
    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        for champ in form.fields.values():
            champ.widget.attrs["class"] = "form-control"
        return form


class ReinitialisationView(_ResetMixin, auth_views.PasswordResetView):
    """UC58 (supposé) : mot de passe oublié, réinitialisation par e-mail."""

    template_name = "registration/reinitialisation.html"
    email_template_name = "registration/email_reinitialisation.txt"
    subject_template_name = "registration/sujet_reinitialisation.txt"
    success_url = reverse_lazy("comptes:reinitialisation_envoyee")


class ReinitialisationConfirmationView(_ResetMixin, auth_views.PasswordResetConfirmView):
    template_name = "registration/reinitialisation_confirmation.html"
    success_url = reverse_lazy("comptes:reinitialisation_terminee")


# ---------------------------------------------------------------------------
# Gestion des utilisateurs (UC49, UC50)
# ---------------------------------------------------------------------------
class UtilisateurListView(RoleRequisMixin, ListView):
    roles_autorises = (ADMIN,)
    template_name = "comptes/utilisateurs.html"
    context_object_name = "utilisateurs"
    paginate_by = settings.ELEMENTS_PAR_PAGE

    def get_queryset(self):
        qs = Utilisateur.objects.select_related("oustaz")
        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(Q(username__icontains=q) | Q(first_name__icontains=q) | Q(last_name__icontains=q))
        role = self.request.GET.get("role")
        if role:
            qs = qs.filter(role=role)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(roles=Role.choices, role_courant=self.request.GET.get("role", ""), q=self.request.GET.get("q", ""))
        return ctx


class UtilisateurCreateView(RoleRequisMixin, CreateView):
    roles_autorises = (ADMIN,)
    model = Utilisateur
    form_class = UtilisateurCreationForm
    template_name = "formulaire.html"
    extra_context = {"titre": "Nouvel utilisateur"}
    success_url = reverse_lazy("comptes:utilisateurs")

    def form_valid(self, form):
        messages.success(self.request, "Utilisateur créé.")
        return super().form_valid(form)


class UtilisateurUpdateView(RoleRequisMixin, UpdateView):
    roles_autorises = (ADMIN,)
    model = Utilisateur
    form_class = UtilisateurModificationForm
    template_name = "formulaire.html"
    success_url = reverse_lazy("comptes:utilisateurs")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["titre"] = f"Modifier l'utilisateur {self.object.username}"
        return ctx

    def form_valid(self, form):
        if self.object == self.request.user and not form.cleaned_data["is_active"]:
            form.add_error("is_active", "Vous ne pouvez pas désactiver votre propre compte.")
            return self.form_invalid(form)
        messages.success(self.request, "Utilisateur mis à jour.")
        return super().form_valid(form)


class UtilisateurRoleView(UtilisateurUpdateView):
    """UC50 : attribuer un rôle."""

    form_class = RoleForm

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["titre"] = f"Rôle de {self.object.username}"
        return ctx

    def form_valid(self, form):
        messages.success(self.request, "Rôle mis à jour.")
        return super(UpdateView, self).form_valid(form)


class UtilisateurMotDePasseView(RoleRequisMixin, View):
    """Définir un nouveau mot de passe pour un utilisateur (par l'administrateur)."""

    roles_autorises = (ADMIN,)

    def _rendu(self, request, cible, form):
        return render(request, "formulaire.html", {"form": form, "titre": f"Mot de passe de {cible.username}"})

    def get(self, request, pk):
        cible = get_object_or_404(Utilisateur, pk=pk)
        return self._rendu(request, cible, DefinirMotDePasseForm(cible))

    def post(self, request, pk):
        cible = get_object_or_404(Utilisateur, pk=pk)
        form = DefinirMotDePasseForm(cible, request.POST)
        if form.is_valid():
            form.save()
            journaliser(JournalAudit.Action.MODIFICATION, cible, "Mot de passe redéfini par l'administrateur")
            messages.success(request, "Mot de passe redéfini.")
            return redirect("comptes:utilisateurs")
        return self._rendu(request, cible, form)


# ---------------------------------------------------------------------------
# Journal d'audit (UC51)
# ---------------------------------------------------------------------------
class JournalView(RoleRequisMixin, ListView):
    roles_autorises = (ADMIN,)
    template_name = "comptes/journal.html"
    context_object_name = "entrees"
    paginate_by = 50

    def get_queryset(self):
        qs = JournalAudit.objects.all()
        action = self.request.GET.get("action")
        if action:
            qs = qs.filter(action=action)
        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(
                Q(nom_utilisateur__icontains=q) | Q(representation__icontains=q)
                | Q(type_objet__icontains=q) | Q(details__icontains=q)
            )
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(actions=JournalAudit.Action.choices, action_courante=self.request.GET.get("action", ""),
                   q=self.request.GET.get("q", ""))
        return ctx


# ---------------------------------------------------------------------------
# Sauvegarde / restauration (UC53, UC54)
# ---------------------------------------------------------------------------
class SauvegardesView(RoleRequisMixin, View):
    roles_autorises = (ADMIN,)

    def get(self, request):
        return render(request, "comptes/sauvegardes.html", {
            "sauvegardes": [(p.name, p.stat().st_size) for p in sauvegardes.lister_sauvegardes()],
            "form": RestaurationForm(),
        })

    def post(self, request):
        chemin = sauvegardes.creer_sauvegarde()
        journaliser(JournalAudit.Action.SAUVEGARDE, details=f"Sauvegarde manuelle : {chemin.name}")
        messages.success(request, f"Sauvegarde créée : {chemin.name}")
        return redirect("comptes:sauvegardes")


class TelechargerSauvegardeView(RoleRequisMixin, View):
    roles_autorises = (ADMIN,)

    def get(self, request, nom):
        chemin = sauvegardes.chemin_sauvegarde(nom)
        if chemin is None:
            raise Http404
        return FileResponse(open(chemin, "rb"), as_attachment=True, filename=chemin.name)


class RestaurerView(RoleRequisMixin, View):
    roles_autorises = (ADMIN,)

    def post(self, request):
        nom = request.POST.get("nom")
        if nom:  # restauration d'une sauvegarde existante sur le serveur
            if request.POST.get("confirmation") != "on":
                messages.error(request, "Cochez la case de confirmation pour restaurer.")
                return redirect("comptes:sauvegardes")
            chemin = sauvegardes.chemin_sauvegarde(nom)
            if chemin is None:
                raise Http404
            return self._restaurer(request, chemin, nom)
        form = RestaurationForm(request.POST, request.FILES)
        if not form.is_valid():
            messages.error(request, "Formulaire de restauration invalide : fichier et confirmation requis.")
            return redirect("comptes:sauvegardes")
        fichier = form.cleaned_data["fichier"]
        with tempfile.TemporaryDirectory() as dossier_tmp:
            chemin = Path(dossier_tmp) / "restauration.json"
            with open(chemin, "wb") as f:
                for morceau in fichier.chunks():
                    f.write(morceau)
            return self._restaurer(request, chemin, fichier.name)

    def _restaurer(self, request, chemin, nom):
        try:
            resultat = sauvegardes.restaurer(chemin)
        except Exception as exc:  # fichier invalide, contraintes...
            journaliser(JournalAudit.Action.ERREUR, details=f"Échec de restauration de {nom} : {exc}")
            messages.error(request, f"La restauration a échoué : {exc}")
        else:
            journaliser(JournalAudit.Action.RESTAURATION, details=f"{nom} : {resultat}")
            messages.success(request, f"Restauration effectuée ({resultat}).")
        return redirect("comptes:sauvegardes")
