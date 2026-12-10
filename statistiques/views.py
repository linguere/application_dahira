from django.shortcuts import render
from django.utils import timezone
from django.views import View

from comptes.audit import journaliser
from comptes.models import JournalAudit
from comptes.permissions import ADMIN, CONSULTANT, TOUS, RoleRequisMixin
from daara.models import Eleve, MemorisationCoran
from talibes.models import Talibe

from .exports import reponse_excel, reponse_pdf
from .forms import MoisForm, PeriodeForm, RapportPersonnaliseForm
from .services import Statistiques, bornes_mois, indicateurs_dashboard


def _pourcentages(repartition):
    total = sum(n for _, n in repartition) or 1
    return [(libelle, n, round(100 * n / total)) for libelle, n in repartition]


class DashboardView(RoleRequisMixin, View):
    """UC34 : tableau de bord (KPIs, répartitions, activités récentes)."""

    roles_autorises = TOUS

    def get(self, request):
        kpis = indicateurs_dashboard()
        contexte = {
            **kpis,
            "statuts": _pourcentages(kpis["repartition_par_statut"]),
            "niveaux": _pourcentages(kpis["repartition_par_niveau"]),
            "derniers_eleves": Eleve.objects.select_related("niveau").order_by("-date_creation")[:5],
            "derniers_hafiz": MemorisationCoran.objects.select_related("eleve")[:5],
        }
        if request.user.a_role(ADMIN, "SECRETAIRE", CONSULTANT):
            contexte["derniers_talibes"] = Talibe.objects.order_by("-date_creation")[:5]
        if request.user.est_administrateur:
            contexte["activites"] = JournalAudit.objects.exclude(
                action__in=[JournalAudit.Action.CONNEXION, JournalAudit.Action.DECONNEXION]
            )[:8]
        return render(request, "statistiques/dashboard.html", contexte)


class StatistiquesTalibesView(RoleRequisMixin, View):
    """UC35 : statistiques détaillées des talibés (inclut UC38, UC39)."""

    roles_autorises = (ADMIN, CONSULTANT)

    def get(self, request):
        form = PeriodeForm(request.GET or None)
        debut = fin = None
        if form.is_valid():
            debut, fin = form.cleaned_data.get("debut"), form.cleaned_data.get("fin")
        stats = Statistiques(debut, fin).calculer_statistiques_dahira()
        maximum = max([n for _, n in stats["evolution_adhesions"]] or [1])
        return render(request, "statistiques/talibes.html", {
            "form": form, "stats": stats, "statuts": _pourcentages(stats["repartition_par_statut"]),
            "maximum": maximum,
        })


class StatistiquesDaaraView(RoleRequisMixin, View):
    """Statistiques du Daara : élèves, niveaux, Hafiz, Oustaz (inclut UC38, UC39)."""

    roles_autorises = (ADMIN, CONSULTANT)

    def get(self, request):
        form = PeriodeForm(request.GET or None)
        debut = fin = None
        if form.is_valid():
            debut, fin = form.cleaned_data.get("debut"), form.cleaned_data.get("fin")
        stats = Statistiques(debut, fin).calculer_statistiques_daara()
        maximum = max([n for _, n in stats["evolution_inscriptions"]] or [1])
        niveaux = _pourcentages([(str(n), nb) for n, nb in stats["repartition_par_niveau"]])
        return render(request, "statistiques/daara.html", {
            "form": form, "stats": stats, "niveaux": niveaux, "maximum": maximum,
        })


# ---------------------------------------------------------------------------
# Rapports (UC40, UC42, UC43, UC44)
# ---------------------------------------------------------------------------
def _sections_rapport(rapport, choix):
    """Construit les sections tabulaires d'un rapport."""
    dahira, daara = rapport["dahira"], rapport["daara"]
    sections = []
    if "synthese" in choix:
        sections.append(("Synthèse", ["Indicateur", "Valeur"], [
            ["Talibés actifs", dahira["total_talibes"]],
            ["Nouvelles adhésions (période)", dahira["nouvelles_adhesions"]],
            ["Élèves actifs", daara["total_eleves"]],
            ["Nouvelles inscriptions (période)", daara["nouvelles_inscriptions"]],
            ["Oustaz actifs", daara["total_oustaz"]],
            ["Hafiz (total)", daara["total_hafiz"]],
            ["Taux de mémorisation", f"{daara['taux_memorisation']} %"],
            ["Progressions de niveau (période)", daara["progressions_periode"]],
            ["Mémorisations (période)", daara["memorisations_periode"]],
            ["Récompenses (période)", daara["recompenses_periode"]],
        ]))
        sections.append(("Répartition des talibés par statut", ["Statut", "Nombre"],
                         [list(x) for x in dahira["repartition_par_statut"]]))
        sections.append(("Répartition des élèves par niveau", ["Niveau", "Nombre"],
                         [[str(n), nb] for n, nb in daara["repartition_par_niveau"]]))
    if "talibes" in choix:
        sections.append(("Nouveaux talibés", ["Identifiant", "Prénom", "Nom", "Statut", "Adhésion"], [
            [t.identifiant_unique, t.prenom, t.nom, t.get_statut_display(), t.date_adhesion.strftime("%d/%m/%Y")]
            for t in rapport["nouveaux_talibes"]
        ]))
    if "eleves" in choix:
        sections.append(("Nouvelles inscriptions", ["Code", "Prénom", "Nom", "Niveau", "Inscription"], [
            [e.code_personnel, e.prenom, e.nom, str(e.niveau), e.date_inscription.strftime("%d/%m/%Y")]
            for e in rapport["nouveaux_eleves"]
        ]))
    if "progressions" in choix:
        sections.append(("Progressions de niveau", ["Élève", "Ancien niveau", "Nouveau niveau", "Date"], [
            [h.eleve.nom_complet, str(h.ancien_niveau), str(h.nouveau_niveau), h.date_changement.strftime("%d/%m/%Y")]
            for h in rapport["progressions"]
        ]))
    if "affectations" in choix:
        sections.append(("Affectations", ["Élève", "Oustaz", "Début", "Fin", "En cours"], [
            [a.eleve.nom_complet, a.oustaz.nom_complet, a.date_debut.strftime("%d/%m/%Y"),
             a.date_fin.strftime("%d/%m/%Y") if a.date_fin else "", a.actif]
            for a in rapport["affectations"]
        ]))
    if "memorisations" in choix:
        sections.append(("Mémorisations du Coran", ["Élève", "Date d'achèvement", "Validée par", "Observations"], [
            [m.eleve.nom_complet, m.date_achevement.strftime("%d/%m/%Y"),
             m.validee_par.nom_complet if m.validee_par else "", m.observations]
            for m in rapport["memorisations"]
        ]))
    if "recompenses" in choix:
        sections.append(("Récompenses", ["Élève", "Type", "Mention", "Date"], [
            [r.eleve.nom_complet, r.get_type_recompense_display(), r.mention, r.date_attribution.strftime("%d/%m/%Y")]
            for r in rapport["recompenses"]
        ]))
    if "charge" in choix:
        sections.append(("Charge de travail des Oustaz", ["Oustaz", "Élèves encadrés"], [
            [o.nom_complet, o.nb_eleves] for o in daara["charge_oustaz"]
        ]))
    return sections


def _reponse_rapport(request, titre, sous_titre, sections, format_rapport, form):
    if format_rapport in ("pdf", "xlsx"):
        journaliser(JournalAudit.Action.EXPORT, details=f"{titre} ({sous_titre}) - {format_rapport}")
    if format_rapport == "pdf":
        return reponse_pdf(titre, sections, sous_titre=sous_titre)
    if format_rapport == "xlsx":
        feuilles = [(intitule[:31], entetes, lignes) for intitule, entetes, lignes in sections]
        premiere, autres = feuilles[0], feuilles[1:]
        return reponse_excel(premiere[0], premiere[1], premiere[2], autres)
    return render(request, "statistiques/rapport.html", {
        "form": form, "titre": titre, "sous_titre": sous_titre, "sections": sections,
    })


class RapportMensuelView(RoleRequisMixin, View):
    """UC40 : rapport mensuel (inclut UC43 export PDF)."""

    roles_autorises = (ADMIN, CONSULTANT)

    def get(self, request):
        donnees = request.GET.copy()
        donnees.setdefault("mois", timezone.localdate().strftime("%Y-%m"))
        form = MoisForm(donnees)
        if not form.is_valid():
            return render(request, "statistiques/rapport.html", {"form": form, "titre": "Rapport mensuel"})
        annee, mois = form.cleaned_data["mois"]
        debut, fin = bornes_mois(annee, mois)
        rapport = Statistiques(debut, fin).generer_rapport("mensuel")
        sections = _sections_rapport(
            rapport, ["synthese", "talibes", "eleves", "progressions", "memorisations", "recompenses"]
        )
        sous_titre = f"Période du {debut:%d/%m/%Y} au {fin:%d/%m/%Y}"
        return _reponse_rapport(request, "Rapport mensuel", sous_titre, sections, request.GET.get("format"), form)


class RapportPersonnaliseView(RoleRequisMixin, View):
    """UC42 : rapport personnalisé (inclut UC43 PDF et UC44 Excel)."""

    roles_autorises = (ADMIN,)

    def get(self, request):
        if "sections" not in request.GET:
            return render(request, "statistiques/rapport.html", {
                "form": RapportPersonnaliseForm(), "titre": "Rapport personnalisé",
            })
        form = RapportPersonnaliseForm(request.GET)
        if not form.is_valid():
            return render(request, "statistiques/rapport.html", {"form": form, "titre": "Rapport personnalisé"})
        d = form.cleaned_data
        rapport = Statistiques(d.get("debut"), d.get("fin")).generer_rapport("personnalise")
        if d.get("statut"):
            rapport["nouveaux_talibes"] = rapport["nouveaux_talibes"].filter(statut=d["statut"])
        if d.get("niveau"):
            rapport["nouveaux_eleves"] = rapport["nouveaux_eleves"].filter(niveau=d["niveau"])
        sections = _sections_rapport(rapport, d["sections"])
        if d.get("debut") or d.get("fin"):
            sous_titre = "Période : " + " ".join(filter(None, [
                f"du {d['debut']:%d/%m/%Y}" if d.get("debut") else "",
                f"au {d['fin']:%d/%m/%Y}" if d.get("fin") else "",
            ]))
        else:
            sous_titre = "Toutes périodes"
        return _reponse_rapport(request, "Rapport personnalisé", sous_titre, sections, d["format"], form)
