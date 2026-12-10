from django.conf import settings
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Count, Prefetch, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from comptes.audit import journaliser
from comptes.models import JournalAudit
from comptes.permissions import ADMIN, OUSTAZ, SECRETAIRE, TOUS, RoleRequisMixin
from statistiques.exports import reponse_tableau
from statistiques.services import Statistiques

from . import documents, services
from .forms import (
    AffectationForm,
    ChangerNiveauForm,
    DesactiverOustazForm,
    EleveForm,
    MemorisationForm,
    NiveauEtudeForm,
    OustazForm,
    RechercheEleveForm,
    RecompenseForm,
    TerminerAffectationForm,
    ValiderMemorisationForm,
)
from .models import (
    AffectationEleveOustaz,
    Eleve,
    MemorisationCoran,
    NiveauEtude,
    Oustaz,
    Recompense,
)


def _erreurs(exc):
    return " ".join(exc.messages) if hasattr(exc, "messages") else str(exc)


def oustaz_connecte(user):
    """Fiche Oustaz liée à l'utilisateur connecté (rôle Oustaz)."""
    return user.oustaz if getattr(user, "est_oustaz", False) else None


def verifier_eleve_de_l_oustaz(user, eleve):
    """Un Oustaz ne peut agir que sur ses propres élèves (« Suivi de ses élèves »)."""
    if user.est_administrateur or not user.est_oustaz:
        return
    oustaz = oustaz_connecte(user)
    if oustaz is None or not eleve.affectations.filter(oustaz=oustaz, actif=True).exists():
        raise PermissionDenied("Cet élève n'est pas encadré par vous.")


# ===========================================================================
# Élèves
# ===========================================================================
def filtrer_eleves(params, user=None):
    """UC13 (inclut UC38) : recherche multicritère code, nom, niveau, Oustaz."""
    form = RechercheEleveForm(params or None)
    qs = Eleve.objects.select_related("niveau").prefetch_related(
        Prefetch(
            "affectations",
            queryset=AffectationEleveOustaz.objects.filter(actif=True).select_related("oustaz"),
            to_attr="affectations_actives",
        )
    )
    etat = "actifs"
    if form.is_valid():
        d = form.cleaned_data
        if d.get("q"):
            for mot in d["q"].split():
                qs = qs.filter(Q(nom__icontains=mot) | Q(prenom__icontains=mot) | Q(code_personnel__icontains=mot))
        if d.get("niveau"):
            qs = qs.filter(niveau=d["niveau"])
        if d.get("oustaz"):
            qs = qs.filter(affectations__oustaz=d["oustaz"], affectations__actif=True)
        if d.get("hafiz") == "oui":
            qs = qs.filter(coran_memorise=True)
        elif d.get("hafiz") == "non":
            qs = qs.filter(coran_memorise=False)
        etat = d.get("etat") or "actifs"
    if etat == "actifs":
        qs = qs.filter(actif=True)
    elif etat == "inactifs":
        qs = qs.filter(actif=False)
    return form, qs.distinct()


class EleveListView(RoleRequisMixin, ListView):
    roles_autorises = TOUS
    template_name = "daara/eleves/liste.html"
    context_object_name = "eleves"
    paginate_by = settings.ELEMENTS_PAR_PAGE

    def get_queryset(self):
        self.form, qs = filtrer_eleves(self.request.GET)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["form"] = self.form
        ctx["total"] = self.object_list.count()
        return ctx


class MesElevesView(RoleRequisMixin, ListView):
    """Espace Oustaz : élèves actuellement encadrés."""

    roles_autorises = (OUSTAZ,)
    template_name = "daara/eleves/mes_eleves.html"
    context_object_name = "eleves"

    def get_queryset(self):
        oustaz = oustaz_connecte(self.request.user)
        if oustaz is None:
            return Eleve.objects.none()
        return oustaz.obtenir_eleves_actuels().select_related("niveau")


class EleveExportView(RoleRequisMixin, View):
    """UC17 : export Excel/PDF avec filtres."""

    roles_autorises = (ADMIN, SECRETAIRE)

    def get(self, request):
        _, qs = filtrer_eleves(request.GET)
        entetes = ["Code", "Prénom", "Nom", "Date de naissance", "Niveau", "Oustaz", "Tuteur",
                   "Inscription", "Hafiz", "Actif"]
        lignes = []
        for e in qs:
            aff = e.affectations_actives[0] if e.affectations_actives else None
            lignes.append([
                e.code_personnel, e.prenom, e.nom, e.date_naissance.strftime("%d/%m/%Y"), str(e.niveau),
                aff.oustaz.nom_complet if aff else "", e.contact_tuteur,
                e.date_inscription.strftime("%d/%m/%Y"), e.coran_memorise, e.actif,
            ])
        format_export = request.GET.get("format", "xlsx")
        journaliser(JournalAudit.Action.EXPORT, details=f"Export {format_export} de {len(lignes)} élève(s)")
        return reponse_tableau(format_export, "Liste des élèves", entetes, lignes)


class EleveDetailView(RoleRequisMixin, DetailView):
    """UC12 : fiche complète de l'élève."""

    roles_autorises = (ADMIN, SECRETAIRE, OUSTAZ)
    model = Eleve
    template_name = "daara/eleves/fiche.html"
    context_object_name = "eleve"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(self.object.obtenir_fiche_complete())
        oustaz = oustaz_connecte(self.request.user)
        ctx["est_mon_eleve"] = bool(oustaz and ctx["oustaz"] and ctx["oustaz"].pk == oustaz.pk)
        return ctx


class EleveProgressionView(RoleRequisMixin, DetailView):
    """UC16 : historique de progression (niveaux et dates)."""

    roles_autorises = (ADMIN, OUSTAZ)
    model = Eleve
    template_name = "daara/eleves/progression.html"
    context_object_name = "eleve"


class EleveCreateView(RoleRequisMixin, CreateView):
    """UC9 : inscrire un élève (inclut UC14)."""

    roles_autorises = (ADMIN, SECRETAIRE)
    model = Eleve
    form_class = EleveForm
    template_name = "formulaire.html"
    extra_context = {"titre": "Inscrire un élève"}

    def form_valid(self, form):
        try:
            self.object = services.inscrire_eleve(form.save(commit=False), form.cleaned_data.get("oustaz_initial"))
        except ValidationError as exc:
            form.add_error(None, _erreurs(exc))
            return self.form_invalid(form)
        messages.success(self.request, f"Élève inscrit avec le code {self.object.code_personnel}.")
        return redirect("daara:eleve_fiche", pk=self.object.pk)


class EleveUpdateView(RoleRequisMixin, UpdateView):
    """UC10 : modifier un élève."""

    roles_autorises = (ADMIN, SECRETAIRE)
    model = Eleve
    form_class = EleveForm
    template_name = "formulaire.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["titre"] = f"Modifier {self.object.nom_complet}"
        return ctx

    def get_success_url(self):
        messages.success(self.request, "Modifications enregistrées.")
        return reverse("daara:eleve_fiche", args=[self.object.pk])


class _ConfirmationView(RoleRequisMixin, View):
    """Vue générique « confirmer puis exécuter une action »."""

    roles_autorises = (ADMIN,)
    modele = None
    titre = ""
    message = ""
    url_retour = ""

    def objet(self, pk):
        return get_object_or_404(self.modele, pk=pk)

    def get(self, request, pk):
        obj = self.objet(pk)
        return render(request, "confirmation.html", {
            "titre": self.titre, "message": self.message.format(obj=obj),
            "retour": reverse(self.url_retour, args=[pk]),
        })

    def post(self, request, pk):
        obj = self.objet(pk)
        try:
            self.executer(obj)
        except ValidationError as exc:
            messages.error(request, _erreurs(exc))
        return redirect(self.url_retour, pk=pk)


class EleveDesactiverView(_ConfirmationView):
    """UC11 : désactiver un élève (départ, fin d'études)."""

    modele = Eleve
    titre = "Désactiver un élève"
    message = "Confirmez-vous la désactivation de {obj} ? Son historique sera conservé."
    url_retour = "daara:eleve_fiche"

    def executer(self, eleve):
        affectation = eleve.obtenir_affectation_active()
        if affectation and affectation.date_debut < timezone.localdate():
            affectation.terminer(commentaire="Élève désactivé")
        eleve.desactiver()
        messages.success(self.request, f"{eleve.nom_complet} a été désactivé.")


class EleveReactiverView(_ConfirmationView):
    modele = Eleve
    titre = "Réactiver un élève"
    message = "Réactiver {obj} ?"
    url_retour = "daara:eleve_fiche"

    def executer(self, eleve):
        eleve.reactiver()
        messages.success(self.request, f"{eleve.nom_complet} a été réactivé.")


class EleveChangerNiveauView(RoleRequisMixin, View):
    """UC14 / UC15 : changer le niveau d'un élève."""

    roles_autorises = (ADMIN, SECRETAIRE)

    def _rendu(self, request, eleve, form):
        return render(request, "formulaire.html", {
            "form": form, "titre": f"Changer le niveau de {eleve.nom_complet}",
            "sous_titre": f"Niveau actuel : {eleve.niveau}",
        })

    def get(self, request, pk):
        eleve = get_object_or_404(Eleve, pk=pk)
        return self._rendu(request, eleve, ChangerNiveauForm(eleve))

    def post(self, request, pk):
        eleve = get_object_or_404(Eleve, pk=pk)
        form = ChangerNiveauForm(eleve, request.POST)
        if form.is_valid():
            try:
                services.changer_niveau(
                    eleve, form.cleaned_data["nouveau_niveau"],
                    form.cleaned_data["date_changement"], form.cleaned_data["commentaire"],
                )
            except ValidationError as exc:
                form.add_error(None, _erreurs(exc))
            else:
                messages.success(request, "Niveau mis à jour.")
                return redirect("daara:eleve_fiche", pk=pk)
        return self._rendu(request, eleve, form)


class EleveAffecterOustazView(RoleRequisMixin, View):
    """UC23 : affecter un élève à un Oustaz (inclut UC22)."""

    roles_autorises = (ADMIN, SECRETAIRE)

    def _rendu(self, request, eleve, form):
        actuel = eleve.obtenir_oustaz_actuel()
        return render(request, "formulaire.html", {
            "form": form, "titre": f"Affecter {eleve.nom_complet} à un Oustaz",
            "sous_titre": (f"Oustaz actuel : {actuel.nom_complet} (l'affectation en cours sera clôturée)"
                           if actuel else "Aucune affectation en cours."),
        })

    def get(self, request, pk):
        eleve = get_object_or_404(Eleve, pk=pk)
        return self._rendu(request, eleve, AffectationForm())

    def post(self, request, pk):
        eleve = get_object_or_404(Eleve, pk=pk)
        form = AffectationForm(request.POST)
        if form.is_valid():
            try:
                services.affecter_eleve_oustaz(
                    eleve, form.cleaned_data["oustaz"], form.cleaned_data["date_debut"],
                    form.cleaned_data["commentaire"],
                )
            except ValidationError as exc:
                form.add_error(None, _erreurs(exc))
            else:
                messages.success(request, "Affectation enregistrée.")
                return redirect("daara:eleve_fiche", pk=pk)
        return self._rendu(request, eleve, form)


class AffectationTerminerView(RoleRequisMixin, View):
    """Clôturer une affectation en cours."""

    roles_autorises = (ADMIN, SECRETAIRE)

    def _rendu(self, request, affectation, form):
        return render(request, "formulaire.html", {
            "form": form, "titre": "Terminer l'affectation", "sous_titre": str(affectation),
        })

    def get(self, request, pk):
        affectation = get_object_or_404(AffectationEleveOustaz, pk=pk, actif=True)
        return self._rendu(request, affectation, TerminerAffectationForm())

    def post(self, request, pk):
        affectation = get_object_or_404(AffectationEleveOustaz, pk=pk, actif=True)
        form = TerminerAffectationForm(request.POST)
        if form.is_valid():
            try:
                services.terminer_affectation(
                    affectation, form.cleaned_data["date_fin"], form.cleaned_data["commentaire"]
                )
            except ValidationError as exc:
                form.add_error(None, _erreurs(exc))
            else:
                messages.success(request, "Affectation terminée.")
                return redirect("daara:eleve_fiche", pk=affectation.eleve_id)
        return self._rendu(request, affectation, form)


# ===========================================================================
# Mémorisation & récompenses
# ===========================================================================
class MemorisationCreateView(RoleRequisMixin, View):
    """UC27 : enregistrer la mémorisation du Coran (inclut UC28 et UC30)."""

    roles_autorises = (ADMIN, OUSTAZ)

    def _contexte(self, request, pk):
        eleve = get_object_or_404(Eleve, pk=pk)
        verifier_eleve_de_l_oustaz(request.user, eleve)
        if hasattr(eleve, "memorisation"):
            messages.info(request, "La mémorisation de cet élève est déjà enregistrée.")
            return eleve, None
        return eleve, oustaz_connecte(request.user)

    def _rendu(self, request, eleve, form):
        return render(request, "formulaire.html", {
            "form": form, "titre": f"Mémorisation du Coran : {eleve.nom_complet}",
        })

    def get(self, request, pk):
        eleve, oustaz = self._contexte(request, pk)
        if hasattr(eleve, "memorisation"):
            return redirect("daara:eleve_fiche", pk=pk)
        return self._rendu(request, eleve, MemorisationForm(oustaz_connecte=oustaz))

    def post(self, request, pk):
        eleve, oustaz = self._contexte(request, pk)
        if hasattr(eleve, "memorisation"):
            return redirect("daara:eleve_fiche", pk=pk)
        form = MemorisationForm(request.POST, oustaz_connecte=oustaz)
        if form.is_valid():
            d = form.cleaned_data
            try:
                services.enregistrer_memorisation(
                    eleve, d["date_achevement"], d["observations"],
                    validee_par=oustaz or d.get("validee_par"),
                    creer_recompense=d["creer_recompense"], mention=d["mention"],
                )
            except ValidationError as exc:
                form.add_error(None, _erreurs(exc))
            else:
                messages.success(request, f"Félicitations ! {eleve.nom_complet} est désormais Hafiz.")
                return redirect("daara:eleve_fiche", pk=pk)
        return self._rendu(request, eleve, form)


class MemorisationValiderView(RoleRequisMixin, View):
    """UC28 : valider une mémorisation. Un Oustaz connecté valide en son nom ;
    un administrateur choisit l'Oustaz validateur."""

    roles_autorises = (ADMIN, OUSTAZ)

    def _rendu(self, request, memorisation, form):
        return render(request, "formulaire.html", {
            "form": form, "titre": "Valider la mémorisation", "sous_titre": str(memorisation),
        })

    def _memorisation(self, request, pk):
        memorisation = get_object_or_404(MemorisationCoran.objects.select_related("eleve"), pk=pk)
        verifier_eleve_de_l_oustaz(request.user, memorisation.eleve)
        return memorisation, oustaz_connecte(request.user)

    def get(self, request, pk):
        memorisation, oustaz = self._memorisation(request, pk)
        if oustaz is not None:
            return render(request, "confirmation.html", {
                "titre": "Valider la mémorisation",
                "message": f"Confirmez-vous valider, en tant qu'Oustaz {oustaz.nom_complet}, {memorisation} ?",
                "retour": reverse("daara:eleve_fiche", args=[memorisation.eleve_id]),
            })
        return self._rendu(request, memorisation, ValiderMemorisationForm())

    def post(self, request, pk):
        memorisation, oustaz = self._memorisation(request, pk)
        if oustaz is not None:
            try:
                memorisation.valider(oustaz)
                messages.success(request, "Mémorisation validée.")
            except ValidationError as exc:
                messages.error(request, _erreurs(exc))
            return redirect("daara:eleve_fiche", pk=memorisation.eleve_id)
        form = ValiderMemorisationForm(request.POST)
        if form.is_valid():
            try:
                memorisation.valider(form.cleaned_data["oustaz"], form.cleaned_data["date_validation"])
            except ValidationError as exc:
                form.add_error(None, _erreurs(exc))
            else:
                messages.success(request, "Mémorisation validée.")
                return redirect("daara:eleve_fiche", pk=memorisation.eleve_id)
        return self._rendu(request, memorisation, form)


class HafizListView(RoleRequisMixin, ListView):
    """UC29 : liste honorifique des Hafiz."""

    roles_autorises = TOUS
    template_name = "daara/hafiz.html"
    context_object_name = "memorisations"
    paginate_by = settings.ELEMENTS_PAR_PAGE

    def get_queryset(self):
        return MemorisationCoran.objects.select_related("eleve", "validee_par").prefetch_related("recompenses")


class CertificatHafizView(RoleRequisMixin, View):
    """genererCertificat() : certificat PDF de mémorisation."""

    roles_autorises = (ADMIN, SECRETAIRE, OUSTAZ)

    def get(self, request, pk):
        memorisation = get_object_or_404(MemorisationCoran.objects.select_related("eleve", "validee_par"), pk=pk)
        return documents.reponse_certificat(memorisation)


class RecompenseListView(RoleRequisMixin, ListView):
    """Liste des récompenses attribuées."""

    roles_autorises = TOUS
    template_name = "daara/recompenses/liste.html"
    context_object_name = "recompenses"
    paginate_by = settings.ELEMENTS_PAR_PAGE

    def get_queryset(self):
        qs = Recompense.objects.select_related("eleve")
        type_r = self.request.GET.get("type")
        if type_r:
            qs = qs.filter(type_recompense=type_r)
        return qs

    def get_context_data(self, **kwargs):
        from .models import TypeRecompense

        ctx = super().get_context_data(**kwargs)
        ctx["types"] = TypeRecompense.choices
        ctx["type_courant"] = self.request.GET.get("type", "")
        return ctx


class RecompenseCreateView(RoleRequisMixin, CreateView):
    """UC31 : attribuer une récompense."""

    roles_autorises = (ADMIN,)
    model = Recompense
    form_class = RecompenseForm
    template_name = "formulaire.html"
    extra_context = {"titre": "Attribuer une récompense"}

    def get_initial(self):
        initial = super().get_initial()
        if "eleve" in self.request.GET:
            initial["eleve"] = self.request.GET["eleve"]
        return initial

    def get_success_url(self):
        messages.success(self.request, "Récompense attribuée.")
        return reverse("daara:eleve_fiche", args=[self.object.eleve_id])


class AttestationRecompenseView(RoleRequisMixin, View):
    """genererAttestation() : attestation PDF de récompense."""

    roles_autorises = (ADMIN, SECRETAIRE, OUSTAZ)

    def get(self, request, pk):
        recompense = get_object_or_404(Recompense.objects.select_related("eleve"), pk=pk)
        return documents.reponse_attestation(recompense)


# ===========================================================================
# Oustaz
# ===========================================================================
class OustazListView(RoleRequisMixin, ListView):
    """UC22 : lister les Oustaz (actifs par défaut)."""

    roles_autorises = (ADMIN, SECRETAIRE)
    template_name = "daara/oustaz/liste.html"
    context_object_name = "oustaz_liste"
    paginate_by = settings.ELEMENTS_PAR_PAGE

    def get_queryset(self):
        qs = Oustaz.objects.annotate(nb_eleves=Count("affectations", filter=Q(affectations__actif=True)))
        etat = self.request.GET.get("etat", "actifs")
        if etat == "actifs":
            qs = qs.filter(actif=True)
        elif etat == "inactifs":
            qs = qs.filter(actif=False)
        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(Q(nom__icontains=q) | Q(prenom__icontains=q) | Q(code_oustaz__icontains=q))
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["etat"] = self.request.GET.get("etat", "actifs")
        ctx["q"] = self.request.GET.get("q", "")
        return ctx


class OustazDetailView(RoleRequisMixin, DetailView):
    """Fiche Oustaz : élèves actuels et historique (obtenirHistoriqueEleves)."""

    roles_autorises = (ADMIN, SECRETAIRE)
    model = Oustaz
    template_name = "daara/oustaz/fiche.html"
    context_object_name = "oustaz"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["affectations_actives"] = self.object.affectations.filter(actif=True).select_related("eleve__niveau")
        ctx["historique"] = self.object.obtenir_historique_eleves().filter(actif=False)
        return ctx


class OustazCreateView(RoleRequisMixin, CreateView):
    """UC18 : créer un Oustaz."""

    roles_autorises = (ADMIN,)
    model = Oustaz
    form_class = OustazForm
    template_name = "formulaire.html"
    extra_context = {"titre": "Nouvel Oustaz"}

    def get_success_url(self):
        messages.success(self.request, f"Oustaz enregistré avec le code {self.object.code_oustaz}.")
        return reverse("daara:oustaz_fiche", args=[self.object.pk])


class OustazUpdateView(RoleRequisMixin, UpdateView):
    roles_autorises = (ADMIN,)
    model = Oustaz
    form_class = OustazForm
    template_name = "formulaire.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["titre"] = f"Modifier {self.object.nom_complet}"
        return ctx

    def get_success_url(self):
        messages.success(self.request, "Modifications enregistrées.")
        return reverse("daara:oustaz_fiche", args=[self.object.pk])


class OustazDesactiverView(RoleRequisMixin, View):
    roles_autorises = (ADMIN,)

    def _rendu(self, request, oustaz, form):
        return render(request, "formulaire.html", {
            "form": form, "titre": f"Désactiver {oustaz.nom_complet}",
            "sous_titre": "Fin de service. Ses élèves doivent d'abord être réaffectés.",
        })

    def get(self, request, pk):
        return self._rendu(request, get_object_or_404(Oustaz, pk=pk), DesactiverOustazForm())

    def post(self, request, pk):
        oustaz = get_object_or_404(Oustaz, pk=pk)
        form = DesactiverOustazForm(request.POST)
        if form.is_valid():
            try:
                oustaz.desactiver(form.cleaned_data["date_fin"])
            except ValidationError as exc:
                form.add_error(None, _erreurs(exc))
            else:
                messages.success(request, f"{oustaz.nom_complet} a été désactivé.")
                return redirect("daara:oustaz_fiche", pk=pk)
        return self._rendu(request, oustaz, form)


class OustazReactiverView(_ConfirmationView):
    modele = Oustaz
    titre = "Réactiver un Oustaz"
    message = "Réactiver {obj} ?"
    url_retour = "daara:oustaz_fiche"

    def executer(self, oustaz):
        oustaz.reactiver()
        messages.success(self.request, f"{oustaz.nom_complet} a été réactivé.")


class ChargeTravailView(RoleRequisMixin, View):
    """UC26 : charge de travail des Oustaz."""

    roles_autorises = (ADMIN,)

    def get(self, request):
        charge = Statistiques().obtenir_charge_oustaz()
        maximum = max([o.nb_eleves for o in charge] or [0])
        return render(request, "daara/oustaz/charge.html", {"charge": charge, "maximum": maximum or 1})


# ===========================================================================
# Niveaux d'étude
# ===========================================================================
class NiveauListView(RoleRequisMixin, ListView):
    """UC48 : liste des niveaux avec le nombre d'élèves."""

    roles_autorises = TOUS
    template_name = "daara/niveaux/liste.html"
    context_object_name = "niveaux"

    def get_queryset(self):
        return NiveauEtude.objects.annotate(nb_eleves=Count("eleves", filter=Q(eleves__actif=True)))


class NiveauCreateView(RoleRequisMixin, CreateView):
    """UC45 : créer un niveau d'étude."""

    roles_autorises = (ADMIN,)
    model = NiveauEtude
    form_class = NiveauEtudeForm
    template_name = "formulaire.html"
    extra_context = {"titre": "Nouveau niveau d'étude"}

    def get_success_url(self):
        messages.success(self.request, "Niveau créé.")
        return reverse("daara:niveaux")


class NiveauUpdateView(RoleRequisMixin, UpdateView):
    """Modifier / activer / désactiver un niveau d'étude."""

    roles_autorises = (ADMIN,)
    model = NiveauEtude
    form_class = NiveauEtudeForm
    template_name = "formulaire.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["titre"] = f"Modifier le niveau {self.object}"
        return ctx

    def form_valid(self, form):
        if not form.cleaned_data["actif"] and self.object.eleves.filter(actif=True).exists():
            form.add_error("actif", "Impossible de désactiver un niveau auquel des élèves actifs sont affectés.")
            return self.form_invalid(form)
        return super().form_valid(form)

    def get_success_url(self):
        messages.success(self.request, "Niveau mis à jour.")
        return reverse("daara:niveaux")


class NiveauSupprimerView(RoleRequisMixin, View):
    roles_autorises = (ADMIN,)

    def get(self, request, pk):
        niveau = get_object_or_404(NiveauEtude, pk=pk)
        return render(request, "confirmation.html", {
            "titre": "Supprimer un niveau", "message": f"Supprimer définitivement le niveau {niveau} ?",
            "retour": reverse("daara:niveaux"),
        })

    def post(self, request, pk):
        from django.db.models import ProtectedError

        niveau = get_object_or_404(NiveauEtude, pk=pk)
        try:
            niveau.delete()
            messages.success(request, "Niveau supprimé.")
        except ProtectedError:
            messages.error(request, "Ce niveau est utilisé par des élèves (ou leur historique) : "
                                    "désactivez-le plutôt que de le supprimer.")
        return redirect("daara:niveaux")
