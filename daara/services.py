"""Couche service : logique métier transactionnelle du Daara."""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import (
    AffectationEleveOustaz,
    Eleve,
    HistoriqueNiveau,
    MemorisationCoran,
    Recompense,
    TypeRecompense,
)


@transaction.atomic
def inscrire_eleve(eleve, oustaz=None):
    """UC9 : inscription + affectation du niveau initial (UC14) et,
    optionnellement, d'un Oustaz (UC23)."""
    eleve.full_clean()
    eleve.save()
    HistoriqueNiveau.objects.create(
        eleve=eleve,
        ancien_niveau=None,
        nouveau_niveau=eleve.niveau,
        date_changement=eleve.date_inscription,
        commentaire="Niveau initial à l'inscription",
    )
    if oustaz is not None:
        affecter_eleve_oustaz(eleve, oustaz, date_debut=eleve.date_inscription)
    return eleve


@transaction.atomic
def changer_niveau(eleve, nouveau_niveau, date_changement=None, commentaire=""):
    """UC14/UC15 : change le niveau en conservant l'historique."""
    if nouveau_niveau is None:
        raise ValidationError("Un élève doit toujours avoir un niveau affecté.")
    if not nouveau_niveau.actif:
        raise ValidationError("Ce niveau d'étude n'est plus actif.")
    eleve = Eleve.objects.select_for_update().get(pk=eleve.pk)
    if eleve.niveau_id == nouveau_niveau.pk:
        raise ValidationError("L'élève est déjà à ce niveau.")
    ancien = eleve.niveau
    eleve.niveau = nouveau_niveau
    eleve.save(update_fields=["niveau", "date_modification"])
    return HistoriqueNiveau.objects.create(
        eleve=eleve,
        ancien_niveau=ancien,
        nouveau_niveau=nouveau_niveau,
        date_changement=date_changement or timezone.localdate(),
        commentaire=commentaire,
    )


@transaction.atomic
def affecter_eleve_oustaz(eleve, oustaz, date_debut=None, commentaire=""):
    """UC23 : crée une affectation ; clôture l'éventuelle affectation active
    (équivalent des triggers trg_check_affectation_unique et
    trg_close_old_affectation)."""
    date_debut = date_debut or timezone.localdate()
    eleve = Eleve.objects.select_for_update().get(pk=eleve.pk)
    if not eleve.actif:
        raise ValidationError("Impossible d'affecter un élève inactif.")
    if not oustaz.est_disponible():
        raise ValidationError("Un Oustaz inactif ne peut recevoir de nouvelles affectations.")

    ancienne = (
        AffectationEleveOustaz.objects.select_for_update()
        .filter(eleve=eleve, actif=True)
        .first()
    )
    if ancienne is not None:
        if ancienne.oustaz_id == oustaz.pk:
            raise ValidationError("L'élève est déjà affecté à cet Oustaz.")
        if date_debut <= ancienne.date_debut:
            raise ValidationError(
                "La nouvelle affectation doit commencer après le début de l'affectation en cours "
                f"({ancienne.date_debut:%d/%m/%Y})."
            )
        ancienne.terminer(date_debut, ancienne.commentaire or f"Remplacé par {oustaz.nom_complet}")

    affectation = AffectationEleveOustaz(
        eleve=eleve, oustaz=oustaz, date_debut=date_debut, commentaire=commentaire
    )
    affectation.full_clean(exclude=["cle_affectation_active"])
    affectation.save()
    return affectation


@transaction.atomic
def terminer_affectation(affectation, date_fin=None, commentaire=""):
    affectation.terminer(date_fin or timezone.localdate(), commentaire)
    return affectation


@transaction.atomic
def enregistrer_memorisation(eleve, date_achevement, observations="", validee_par=None,
                             date_validation=None, creer_recompense=False, mention=""):
    """UC27 : enregistre la mémorisation complète du Coran, déclenche la
    validation (UC28) et, si demandé, crée la récompense associée (UC30)."""
    if hasattr(eleve, "memorisation"):
        raise ValidationError("La mémorisation de cet élève est déjà enregistrée.")
    memorisation = MemorisationCoran(eleve=eleve, date_achevement=date_achevement, observations=observations)
    if validee_par is not None:
        memorisation.validee_par = validee_par
        memorisation.date_validation = date_validation or timezone.localdate()
    memorisation.full_clean()
    memorisation.save()  # met à jour coran_memorise sur l'élève
    if creer_recompense:
        recompense = Recompense(
            eleve=eleve,
            memorisation=memorisation,
            type_recompense=TypeRecompense.MEMORISATION,
            description="Achèvement de la mémorisation complète du Saint Coran",
            date_attribution=date_achevement,
            mention=mention,
        )
        recompense.full_clean()
        recompense.save()
    return memorisation
