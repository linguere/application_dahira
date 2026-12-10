from django.conf import settings
from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from comptes.audit import journaliser
from comptes.models import JournalAudit
from comptes.permissions import ADMIN, CONSULTANT, SECRETAIRE, RoleRequisMixin
from statistiques.exports import reponse_tableau

from .forms import RechercheTalibeForm, StatutTalibeForm, TalibeForm
from .models import Talibe


def filtrer_talibes(params):
    """UC4 / UC7 / UC38 : recherche multicritère et filtre par catégorie."""
    form = RechercheTalibeForm(params or None)
    qs = Talibe.objects.all()
    etat = "actifs"
    if form.is_valid():
        q = form.cleaned_data.get("q")
        if q:
            for mot in q.split():
                qs = qs.filter(
                    Q(nom__icontains=mot) | Q(prenom__icontains=mot)
                    | Q(identifiant_unique__icontains=mot) | Q(telephone__icontains=mot)
                )
        if form.cleaned_data.get("statut"):
            qs = qs.filter(statut=form.cleaned_data["statut"])
        etat = form.cleaned_data.get("etat") or "actifs"
    if etat == "actifs":
        qs = qs.filter(actif=True)
    elif etat == "inactifs":
        qs = qs.filter(actif=False)
    return form, qs


class TalibeListView(RoleRequisMixin, ListView):
    """UC4 Rechercher, UC7 Lister par statut."""

    roles_autorises = (ADMIN, SECRETAIRE, CONSULTANT)
    template_name = "talibes/liste.html"
    context_object_name = "talibes"
    paginate_by = settings.ELEMENTS_PAR_PAGE

    def get_queryset(self):
        self.form, qs = filtrer_talibes(self.request.GET)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["form"] = self.form
        ctx["total"] = self.object_list.count()
        return ctx


class TalibeExportView(RoleRequisMixin, View):
    """UC8 : export Excel ou PDF de la liste filtrée."""

    roles_autorises = (ADMIN, SECRETAIRE)

    def get(self, request):
        _, qs = filtrer_talibes(request.GET)
        entetes = ["Identifiant", "Prénom", "Nom", "Statut", "Téléphone", "Adresse", "Date d'adhésion", "Actif"]
        lignes = [
            [t.identifiant_unique, t.prenom, t.nom, t.get_statut_display(), t.telephone, t.adresse,
             t.date_adhesion.strftime("%d/%m/%Y"), t.actif]
            for t in qs
        ]
        format_export = request.GET.get("format", "xlsx")
        journaliser(JournalAudit.Action.EXPORT, details=f"Export {format_export} de {len(lignes)} talibé(s)")
        return reponse_tableau(format_export, "Liste des talibés", entetes, lignes)


class TalibeDetailView(RoleRequisMixin, DetailView):
    """UC6 : consulter la fiche d'un talibé."""

    roles_autorises = (ADMIN, SECRETAIRE, CONSULTANT)
    model = Talibe
    template_name = "talibes/fiche.html"
    context_object_name = "talibe"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        if self.request.user.a_role(ADMIN, SECRETAIRE):
            ctx["historique"] = JournalAudit.objects.filter(
                type_objet=Talibe._meta.verbose_name, id_objet=self.object.pk
            )[:20]
        return ctx


class TalibeCreateView(RoleRequisMixin, CreateView):
    """UC1 : créer un talibé (inclut UC5)."""

    roles_autorises = (ADMIN, SECRETAIRE)
    model = Talibe
    form_class = TalibeForm
    template_name = "formulaire.html"
    extra_context = {"titre": "Nouveau talibé"}

    def form_valid(self, form):
        reponse = super().form_valid(form)
        messages.success(
            self.request, f"Talibé enregistré avec l'identifiant {self.object.identifiant_unique}."
        )
        return reponse

    def get_success_url(self):
        return reverse("talibes:fiche", args=[self.object.pk])


class TalibeUpdateView(RoleRequisMixin, UpdateView):
    """UC2 : modifier un talibé (l'historique est journalisé)."""

    roles_autorises = (ADMIN, SECRETAIRE)
    model = Talibe
    form_class = TalibeForm
    template_name = "formulaire.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["titre"] = f"Modifier {self.object.nom_complet}"
        return ctx

    def form_valid(self, form):
        messages.success(self.request, "Modifications enregistrées.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("talibes:fiche", args=[self.object.pk])


class TalibeStatutView(TalibeUpdateView):
    """UC5 : affecter / modifier le statut Dahira."""

    form_class = StatutTalibeForm

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["titre"] = f"Statut Dahira de {self.object.nom_complet}"
        return ctx


class TalibeDesactiverView(RoleRequisMixin, View):
    """UC3 : suppression logique (confirmation demandée)."""

    roles_autorises = (ADMIN,)
    template_name = "confirmation.html"

    def get(self, request, pk):
        talibe = get_object_or_404(Talibe, pk=pk)
        return render(request, self.template_name, {
            "titre": "Supprimer un talibé",
            "message": f"Confirmez-vous la suppression (désactivation) de {talibe} ? "
                       "Ses données seront conservées dans l'historique.",
            "retour": reverse("talibes:fiche", args=[pk]),
        })

    def post(self, request, pk):
        talibe = get_object_or_404(Talibe, pk=pk)
        talibe.desactiver()
        messages.success(request, f"{talibe.nom_complet} a été marqué comme inactif.")
        return redirect("talibes:fiche", pk=pk)


class TalibeReactiverView(RoleRequisMixin, View):
    roles_autorises = (ADMIN,)

    def post(self, request, pk):
        talibe = get_object_or_404(Talibe, pk=pk)
        talibe.reactiver()
        messages.success(request, f"{talibe.nom_complet} a été réactivé.")
        return redirect("talibes:fiche", pk=pk)
