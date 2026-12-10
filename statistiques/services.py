"""Classe utilitaire Statistiques (diagramme de classes §10) : non persistée,
calculée en temps réel à partir des autres entités."""

from datetime import date, timedelta

from django.core.cache import cache
from django.db.models import Count, Q
from django.db.models.functions import TruncMonth

from daara.models import (
    AffectationEleveOustaz,
    Eleve,
    HistoriqueNiveau,
    MemorisationCoran,
    NiveauEtude,
    Oustaz,
    Recompense,
)
from talibes.models import StatutDahira, Talibe

DUREE_CACHE = 300  # 5 minutes


class Statistiques:
    def __init__(self, debut=None, fin=None):
        self.debut = debut
        self.fin = fin

    # --- Attributs (calculés) -----------------------------------------------
    @property
    def total_talibes(self):
        return Talibe.objects.actifs().count()

    @property
    def total_eleves(self):
        return Eleve.objects.actifs().count()

    @property
    def total_oustaz(self):
        return Oustaz.objects.filter(actif=True).count()

    @property
    def total_hafiz(self):
        return Eleve.objects.hafiz().count()

    @property
    def repartition_par_statut(self):
        comptes = dict(
            Talibe.objects.actifs().values_list("statut").annotate(n=Count("pk")).values_list("statut", "n")
        )
        return [(libelle, comptes.get(valeur, 0)) for valeur, libelle in StatutDahira.choices]

    @property
    def repartition_par_niveau(self):
        return [
            (n, n.nb)
            for n in NiveauEtude.objects.annotate(nb=Count("eleves", filter=Q(eleves__actif=True)))
        ]

    # --- Méthodes -----------------------------------------------------------
    def _periode(self, qs, champ):
        if self.debut:
            qs = qs.filter(**{f"{champ}__gte": self.debut})
        if self.fin:
            qs = qs.filter(**{f"{champ}__lte": self.fin})
        return qs

    def filtrer_par_periode(self, qs, champ):
        return self._periode(qs, champ)

    def filtrer_par_categorie(self, categorie):
        """Catégories : statut Dahira (LAZIM, ZIKR...) ou code de niveau."""
        if categorie in StatutDahira.values:
            return Talibe.objects.actifs().filter(statut=categorie)
        return Eleve.objects.actifs().filter(niveau_id=categorie)

    def calculer_statistiques_dahira(self):
        adhesions = self._periode(Talibe.objects.all(), "date_adhesion")
        return {
            "total_talibes": self.total_talibes,
            "total_inactifs": Talibe.objects.filter(actif=False).count(),
            "repartition_par_statut": self.repartition_par_statut,
            "nouvelles_adhesions": adhesions.count(),
            "evolution_adhesions": self._evolution(adhesions, "date_adhesion"),
        }

    def calculer_statistiques_daara(self):
        inscriptions = self._periode(Eleve.objects.all(), "date_inscription")
        return {
            "total_eleves": self.total_eleves,
            "total_oustaz": self.total_oustaz,
            "total_hafiz": self.total_hafiz,
            "taux_memorisation": self.obtenir_taux_memorisation(),
            "repartition_par_niveau": self.repartition_par_niveau,
            "nouvelles_inscriptions": inscriptions.count(),
            "evolution_inscriptions": self.obtenir_evolution_inscriptions(),
            "charge_oustaz": self.obtenir_charge_oustaz(),
            "memorisations_periode": self._periode(MemorisationCoran.objects.all(), "date_achevement").count(),
            "recompenses_periode": self._periode(Recompense.objects.all(), "date_attribution").count(),
            "progressions_periode": self._periode(
                HistoriqueNiveau.objects.exclude(ancien_niveau=None), "date_changement"
            ).count(),
        }

    def obtenir_taux_memorisation(self):
        """Pourcentage d'élèves (actifs ou non) ayant mémorisé le Coran."""
        total = Eleve.objects.count()
        return round(100 * Eleve.objects.hafiz().count() / total, 1) if total else 0.0

    def _evolution(self, qs, champ):
        lignes = (
            qs.annotate(mois=TruncMonth(champ)).values("mois").annotate(n=Count("pk")).order_by("mois")
        )
        return [(l["mois"], l["n"]) for l in lignes if l["mois"]]

    def obtenir_evolution_inscriptions(self):
        return self._evolution(self._periode(Eleve.objects.all(), "date_inscription"), "date_inscription")

    def obtenir_charge_oustaz(self):
        return list(
            Oustaz.objects.filter(actif=True)
            .annotate(nb_eleves=Count("affectations", filter=Q(affectations__actif=True)))
            .order_by("-nb_eleves", "nom")
        )

    def generer_rapport(self, type_rapport="mensuel"):
        """Retourne un dictionnaire de données de rapport pour la période."""
        return {
            "type": type_rapport,
            "debut": self.debut,
            "fin": self.fin,
            "dahira": self.calculer_statistiques_dahira(),
            "daara": self.calculer_statistiques_daara(),
            "nouveaux_talibes": self._periode(Talibe.objects.all(), "date_adhesion"),
            "nouveaux_eleves": self._periode(Eleve.objects.select_related("niveau"), "date_inscription"),
            "progressions": self._periode(
                HistoriqueNiveau.objects.exclude(ancien_niveau=None).select_related(
                    "eleve", "ancien_niveau", "nouveau_niveau"
                ),
                "date_changement",
            ),
            "memorisations": self._periode(
                MemorisationCoran.objects.select_related("eleve", "validee_par"), "date_achevement"
            ),
            "recompenses": self._periode(Recompense.objects.select_related("eleve"), "date_attribution"),
            "affectations": self._periode(
                AffectationEleveOustaz.objects.select_related("eleve", "oustaz"), "date_debut"
            ),
        }


def indicateurs_dashboard():
    """KPIs du tableau de bord (UC34), mis en cache quelques minutes."""
    donnees = cache.get("dashboard_kpis")
    if donnees is None:
        s = Statistiques()
        donnees = {
            "total_talibes": s.total_talibes,
            "total_eleves": s.total_eleves,
            "total_oustaz": s.total_oustaz,
            "total_hafiz": s.total_hafiz,
            "taux_memorisation": s.obtenir_taux_memorisation(),
            "repartition_par_statut": s.repartition_par_statut,
            "repartition_par_niveau": [(str(n), nb) for n, nb in s.repartition_par_niveau],
        }
        cache.set("dashboard_kpis", donnees, DUREE_CACHE)
    return donnees


def invalider_cache_statistiques(*args, **kwargs):
    cache.delete("dashboard_kpis")


def bornes_mois(annee, mois):
    debut = date(annee, mois, 1)
    fin = date(annee + (mois == 12), mois % 12 + 1, 1)
    return debut, fin - timedelta(days=1)
