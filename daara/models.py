from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from talibes.models import ModeleAvecIdentifiantGenere

AGE_MINIMUM_INSCRIPTION = 5


def calculer_age(naissance, a_la_date=None):
    a_la_date = a_la_date or timezone.localdate()
    return a_la_date.year - naissance.year - (
        (a_la_date.month, a_la_date.day) < (naissance.month, naissance.day)
    )


# ---------------------------------------------------------------------------
# NiveauEtude (§6)
# ---------------------------------------------------------------------------
class NiveauEtude(models.Model):
    code_niveau = models.CharField("code niveau", max_length=20, primary_key=True)
    libelle = models.CharField("libellé", max_length=100, unique=True)
    description = models.TextField(blank=True)
    ordre = models.PositiveIntegerField(unique=True, help_text="Position dans le cursus (1, 2, 3...)")
    actif = models.BooleanField(default=True)

    class Meta:
        verbose_name = "niveau d'étude"
        verbose_name_plural = "niveaux d'étude"
        ordering = ["ordre"]

    def __str__(self):
        return f"{self.ordre}. {self.libelle}"

    @classmethod
    def creer_niveau(cls, donnees):
        niveau = cls(**donnees)
        niveau.full_clean()
        niveau.save()
        return niveau

    def modifier_niveau(self, donnees):
        for cle, valeur in donnees.items():
            if cle != "code_niveau":
                setattr(self, cle, valeur)
        self.full_clean()
        self.save()

    def obtenir_niveau_suivant(self):
        return NiveauEtude.objects.filter(ordre__gt=self.ordre, actif=True).order_by("ordre").first()

    def obtenir_niveau_precedent(self):
        return NiveauEtude.objects.filter(ordre__lt=self.ordre, actif=True).order_by("-ordre").first()

    def compter_eleves(self):
        return self.eleves.filter(actif=True).count()


# ---------------------------------------------------------------------------
# Oustaz (§5)
# ---------------------------------------------------------------------------
class Oustaz(ModeleAvecIdentifiantGenere):
    PREFIXE = "OUS"
    CHAMP_IDENTIFIANT = "code_oustaz"

    code_oustaz = models.CharField("code Oustaz", max_length=20, primary_key=True, editable=False, blank=True)
    prenom = models.CharField("prénom", max_length=50)
    nom = models.CharField(max_length=50, db_index=True)
    telephone = models.CharField("téléphone", max_length=20, blank=True)
    email = models.EmailField("e-mail", unique=True, null=True, blank=True)
    adresse = models.CharField(max_length=255, blank=True)
    date_debut = models.DateField("date de début de service", default=timezone.localdate)
    date_fin = models.DateField("date de fin de service", null=True, blank=True)
    actif = models.BooleanField(default=True, db_index=True)
    specialite = models.CharField("spécialité", max_length=100, blank=True)
    date_creation = models.DateTimeField("date de création", auto_now_add=True)
    date_modification = models.DateTimeField("date de modification", auto_now=True)

    class Meta:
        verbose_name = "Oustaz"
        verbose_name_plural = "Oustaz"
        ordering = ["nom", "prenom"]
        constraints = [
            models.CheckConstraint(
                condition=Q(date_fin__isnull=True) | Q(date_fin__gte=models.F("date_debut")),
                name="chk_oustaz_dates_service",
            )
        ]

    def __str__(self):
        return f"{self.prenom} {self.nom} ({self.code_oustaz})"

    @property
    def nom_complet(self):
        return f"{self.prenom} {self.nom}"

    def clean(self):
        if self.email == "":
            self.email = None
        if self.date_fin and self.date_debut and self.date_fin < self.date_debut:
            raise ValidationError({"date_fin": "La date de fin doit être postérieure à la date de début."})

    # --- Méthodes du diagramme de classes -----------------------------------
    def desactiver(self, date_fin=None):
        if self.obtenir_eleves_actuels().exists():
            raise ValidationError(
                "Cet Oustaz encadre encore des élèves : réaffectez-les avant de le désactiver."
            )
        self.date_fin = date_fin or timezone.localdate()
        if self.date_fin < self.date_debut:
            raise ValidationError("La date de fin ne peut être antérieure à la date de début.")
        self.actif = False
        self.save(update_fields=["actif", "date_fin", "date_modification"])

    def reactiver(self):
        self.actif = True
        self.date_fin = None
        self.save(update_fields=["actif", "date_fin", "date_modification"])

    def obtenir_eleves_actuels(self):
        return Eleve.objects.filter(affectations__oustaz=self, affectations__actif=True).distinct()

    def obtenir_nombre_eleves(self):
        return self.affectations.filter(actif=True).count()

    def obtenir_historique_eleves(self):
        return self.affectations.select_related("eleve").order_by("-date_debut")

    def calculer_duree_service(self):
        """Durée de service en jours."""
        fin = self.date_fin or timezone.localdate()
        return (fin - self.date_debut).days

    def est_disponible(self):
        return self.actif


# ---------------------------------------------------------------------------
# Eleve (§4)
# ---------------------------------------------------------------------------
class EleveQuerySet(models.QuerySet):
    def actifs(self):
        return self.filter(actif=True)

    def hafiz(self):
        return self.filter(coran_memorise=True)


class Eleve(ModeleAvecIdentifiantGenere):
    PREFIXE = "ELV"
    CHAMP_IDENTIFIANT = "code_personnel"

    code_personnel = models.CharField("code personnel", max_length=20, primary_key=True, editable=False, blank=True)
    prenom = models.CharField("prénom", max_length=50)
    nom = models.CharField(max_length=50, db_index=True)
    adresse = models.CharField(max_length=255, blank=True)
    date_naissance = models.DateField("date de naissance")
    lieu_naissance = models.CharField("lieu de naissance", max_length=100, blank=True)
    identite_parents = models.CharField("identité des parents", max_length=255, blank=True)
    contact_tuteur = models.CharField("contact du tuteur", max_length=50)
    date_inscription = models.DateField("date d'inscription", default=timezone.localdate)
    niveau = models.ForeignKey(
        NiveauEtude,
        verbose_name="niveau actuel",
        on_delete=models.PROTECT,  # un niveau ne peut être supprimé s'il a des élèves
        related_name="eleves",
    )
    coran_memorise = models.BooleanField("Coran mémorisé", default=False)
    date_memorisation_coran = models.DateField("date de mémorisation du Coran", null=True, blank=True)
    actif = models.BooleanField(default=True, db_index=True)
    date_creation = models.DateTimeField("date de création", auto_now_add=True)
    date_modification = models.DateTimeField("date de modification", auto_now=True)

    oustaz = models.ManyToManyField(
        Oustaz, through="AffectationEleveOustaz", related_name="eleves", blank=True
    )

    objects = EleveQuerySet.as_manager()

    class Meta:
        verbose_name = "élève"
        verbose_name_plural = "élèves"
        ordering = ["nom", "prenom"]
        indexes = [models.Index(fields=["nom", "prenom"])]
        constraints = [
            models.CheckConstraint(
                condition=Q(date_naissance__lt=models.F("date_inscription")),
                name="chk_eleve_naissance_avant_inscription",
            ),
            models.CheckConstraint(
                condition=Q(date_memorisation_coran__isnull=True)
                | Q(date_memorisation_coran__gte=models.F("date_inscription")),
                name="chk_eleve_memorisation_apres_inscription",
            ),
        ]

    def __str__(self):
        return f"{self.prenom} {self.nom} ({self.code_personnel})"

    @property
    def nom_complet(self):
        return f"{self.prenom} {self.nom}"

    def clean(self):
        erreurs = {}
        if self.date_naissance and self.date_inscription:
            if self.date_naissance >= self.date_inscription:
                erreurs["date_naissance"] = "La date de naissance doit être antérieure à la date d'inscription."
            elif calculer_age(self.date_naissance, self.date_inscription) < AGE_MINIMUM_INSCRIPTION:
                erreurs["date_naissance"] = (
                    f"L'âge minimum d'inscription est de {AGE_MINIMUM_INSCRIPTION} ans."
                )
        if self.date_memorisation_coran and self.date_inscription:
            if self.date_memorisation_coran < self.date_inscription:
                erreurs["date_memorisation_coran"] = (
                    "La date de mémorisation ne peut être antérieure à la date d'inscription."
                )
        if erreurs:
            raise ValidationError(erreurs)

    # --- Méthodes du diagramme de classes (logique dans daara.services) -----
    def obtenir_niveau_actuel(self):
        return self.niveau

    def obtenir_affectation_active(self):
        return self.affectations.filter(actif=True).select_related("oustaz").first()

    def obtenir_oustaz_actuel(self):
        affectation = self.obtenir_affectation_active()
        return affectation.oustaz if affectation else None

    def calculer_age(self):
        return calculer_age(self.date_naissance)

    def calculer_duree_etudes(self):
        """Durée des études en jours depuis l'inscription."""
        return (timezone.localdate() - self.date_inscription).days

    def affecter_niveau(self, niveau, commentaire=""):
        from .services import changer_niveau

        return changer_niveau(self, niveau, commentaire=commentaire)

    changer_niveau = affecter_niveau

    def affecter_oustaz(self, oustaz, date_debut=None, commentaire=""):
        from .services import affecter_eleve_oustaz

        return affecter_eleve_oustaz(self, oustaz, date_debut=date_debut, commentaire=commentaire)

    def marquer_coran_memorise(self, date_achevement):
        self.coran_memorise = True
        self.date_memorisation_coran = date_achevement
        self.full_clean()
        self.save(update_fields=["coran_memorise", "date_memorisation_coran", "date_modification"])

    def obtenir_fiche_complete(self):
        """EleveDetailDTO."""
        return {
            "eleve": self,
            "age": self.calculer_age(),
            "niveau": self.niveau,
            "oustaz": self.obtenir_oustaz_actuel(),
            "affectations": self.affectations.select_related("oustaz").order_by("-date_debut"),
            "progression": self.historique_niveaux.select_related("ancien_niveau", "nouveau_niveau"),
            "memorisation": getattr(self, "memorisation", None),
            "recompenses": self.recompenses.order_by("-date_attribution"),
        }

    def desactiver(self):
        self.actif = False
        self.save(update_fields=["actif", "date_modification"])

    def reactiver(self):
        self.actif = True
        self.save(update_fields=["actif", "date_modification"])


class HistoriqueNiveau(models.Model):
    """Historique des changements de niveau (UC15, UC16 « Consulter progression »).

    Classe ajoutée par rapport au diagramme : celui-ci demande de « conserver
    l'historique » des niveaux sans définir de classe pour le stocker.
    """

    eleve = models.ForeignKey(Eleve, on_delete=models.CASCADE, related_name="historique_niveaux")
    ancien_niveau = models.ForeignKey(
        NiveauEtude, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    nouveau_niveau = models.ForeignKey(NiveauEtude, on_delete=models.PROTECT, related_name="+")
    date_changement = models.DateField("date du changement", default=timezone.localdate)
    commentaire = models.CharField(max_length=255, blank=True)
    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "changement de niveau"
        verbose_name_plural = "historique des niveaux"
        ordering = ["-date_changement", "-date_creation"]

    def __str__(self):
        return f"{self.eleve} : {self.ancien_niveau or '—'} → {self.nouveau_niveau}"


# ---------------------------------------------------------------------------
# AffectationEleveOustaz (§7)
# ---------------------------------------------------------------------------
class AffectationEleveOustaz(models.Model):
    id_affectation = models.AutoField(primary_key=True)
    eleve = models.ForeignKey(
        Eleve, on_delete=models.CASCADE, related_name="affectations", db_column="code_eleve"
    )
    oustaz = models.ForeignKey(
        Oustaz, on_delete=models.PROTECT, related_name="affectations", db_column="code_oustaz"
    )
    date_debut = models.DateField("date de début", default=timezone.localdate)
    date_fin = models.DateField("date de fin", null=True, blank=True)
    actif = models.BooleanField(default=True, db_index=True)
    commentaire = models.CharField(max_length=255, blank=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    # Équivalent MySQL de l'index unique partiel « idx_affectation_active_unique » :
    # vaut le code de l'élève quand l'affectation est active, NULL sinon
    # (MySQL autorise plusieurs NULL dans un index unique).
    cle_affectation_active = models.CharField(max_length=20, null=True, unique=True, editable=False)

    class Meta:
        verbose_name = "affectation élève-Oustaz"
        verbose_name_plural = "affectations élèves-Oustaz"
        ordering = ["-date_debut", "-id_affectation"]
        constraints = [
            models.CheckConstraint(
                condition=Q(date_fin__isnull=True) | Q(date_fin__gt=models.F("date_debut")),
                name="chk_dates_affectation",
            )
        ]

    def __str__(self):
        return f"{self.eleve.nom_complet} → {self.oustaz.nom_complet} ({self.date_debut:%d/%m/%Y})"

    def clean(self):
        erreurs = {}
        if self.date_fin and self.date_debut and self.date_fin <= self.date_debut:
            erreurs["date_fin"] = "La date de fin doit être postérieure à la date de début."
        if self.eleve_id and self.date_debut and self.date_debut < self.eleve.date_inscription:
            erreurs["date_debut"] = (
                "La date de début doit être postérieure ou égale à la date d'inscription de l'élève."
            )
        if self.actif and self.oustaz_id and not self.oustaz.actif:
            erreurs["oustaz"] = "Un Oustaz inactif ne peut recevoir de nouvelles affectations."
        if erreurs:
            raise ValidationError(erreurs)

    def save(self, *args, **kwargs):
        self.cle_affectation_active = self.eleve_id if self.actif else None
        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = set(kwargs["update_fields"]) | {"cle_affectation_active"}
        super().save(*args, **kwargs)

    # --- Méthodes du diagramme de classes -----------------------------------
    def terminer(self, date_fin=None, commentaire=""):
        self.date_fin = date_fin or timezone.localdate()
        if self.date_fin <= self.date_debut:
            raise ValidationError("La date de fin doit être postérieure à la date de début.")
        self.actif = False
        if commentaire:
            self.commentaire = commentaire
        self.save(update_fields=["date_fin", "actif", "commentaire"])

    def obtenir_duree(self):
        """Durée de l'affectation en jours."""
        return ((self.date_fin or timezone.localdate()) - self.date_debut).days

    def est_actif(self):
        return self.actif

    def changer_oustaz(self, nouvel_oustaz, date_debut=None, commentaire=""):
        from .services import affecter_eleve_oustaz

        return affecter_eleve_oustaz(self.eleve, nouvel_oustaz, date_debut=date_debut, commentaire=commentaire)


# ---------------------------------------------------------------------------
# MemorisationCoran (§8)
# ---------------------------------------------------------------------------
class MemorisationCoran(models.Model):
    id_memorisation = models.AutoField(primary_key=True)
    eleve = models.OneToOneField(
        Eleve, on_delete=models.CASCADE, related_name="memorisation", db_column="code_eleve"
    )
    date_achevement = models.DateField("date d'achèvement")
    observations = models.TextField(blank=True)
    validee_par = models.ForeignKey(
        Oustaz,
        verbose_name="validée par",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="memorisations_validees",
        db_column="validee_par",
    )
    date_validation = models.DateField("date de validation", null=True, blank=True)
    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "mémorisation du Coran"
        verbose_name_plural = "mémorisations du Coran"
        ordering = ["-date_achevement"]

    def __str__(self):
        return f"Hafiz : {self.eleve.nom_complet} ({self.date_achevement:%d/%m/%Y})"

    def clean(self):
        if self.eleve_id and self.date_achevement and self.date_achevement < self.eleve.date_inscription:
            raise ValidationError(
                {"date_achevement": "La date de mémorisation ne peut être antérieure à la date d'inscription."}
            )
        if self.date_validation and self.date_achevement and self.date_validation < self.date_achevement:
            raise ValidationError(
                {"date_validation": "La date de validation ne peut précéder la date d'achèvement."}
            )

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Équivalent du trigger trg_update_coran_memorise
        eleve = self.eleve
        if not eleve.coran_memorise or eleve.date_memorisation_coran != self.date_achevement:
            eleve.marquer_coran_memorise(self.date_achevement)

    @property
    def est_validee(self):
        return self.validee_par_id is not None and self.date_validation is not None

    def valider(self, oustaz, date_validation=None):
        if oustaz is None:
            raise ValidationError("Un Oustaz validateur est requis.")
        self.validee_par = oustaz
        self.date_validation = date_validation or timezone.localdate()
        self.full_clean()
        self.save(update_fields=["validee_par", "date_validation"])

    def obtenir_recompenses(self):
        return self.recompenses.all()


# ---------------------------------------------------------------------------
# Recompense (§9)
# ---------------------------------------------------------------------------
class TypeRecompense(models.TextChoices):
    MEMORISATION = "MEMORISATION", "Mémorisation Coran"
    EXCELLENCE = "EXCELLENCE", "Excellence"
    ASSIDUITE = "ASSIDUITE", "Assiduité"
    PROGRESSION = "PROGRESSION", "Progression"
    COMPORTEMENT = "COMPORTEMENT", "Comportement"
    AUTRE = "AUTRE", "Autre"


class Recompense(models.Model):
    id_recompense = models.AutoField(primary_key=True)
    eleve = models.ForeignKey(
        Eleve, on_delete=models.CASCADE, related_name="recompenses", db_column="code_eleve"
    )
    memorisation = models.ForeignKey(
        MemorisationCoran,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recompenses",
        db_column="id_memorisation",
    )
    type_recompense = models.CharField("type de récompense", max_length=30, choices=TypeRecompense.choices)
    description = models.TextField(blank=True)
    date_attribution = models.DateField("date d'attribution", default=timezone.localdate)
    mention = models.CharField(max_length=100, blank=True)
    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "récompense"
        verbose_name_plural = "récompenses"
        ordering = ["-date_attribution"]

    def __str__(self):
        return f"{self.get_type_recompense_display()} - {self.eleve.nom_complet}"

    def clean(self):
        if self.memorisation_id and self.eleve_id and self.memorisation.eleve_id != self.eleve_id:
            raise ValidationError({"memorisation": "La mémorisation liée doit concerner le même élève."})

    def lier_memorisation(self, memorisation):
        self.memorisation = memorisation
        self.full_clean()
        self.save(update_fields=["memorisation"])

    def obtenir_eleve(self):
        return self.eleve
