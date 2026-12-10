from django.db import IntegrityError, models, transaction
from django.utils import timezone


class StatutDahira(models.TextChoices):
    """Énumération StatutDahira (diagramme de classes)."""

    LAZIM = "LAZIM", "Lazim"
    ZIKR = "ZIKR", "Zikr"
    MOUKHADAM = "MOUKHADAM", "Moukhadam"
    DOYEN = "DOYEN", "Doyen"
    MEMBRE = "MEMBRE", "Membre"


def generer_identifiant(modele, champ, prefixe, annee=None):
    """Factory d'identifiants : PREFIXE + année + numéro séquentiel sur 3 chiffres
    (ex. TLB2025001). Le séquentiel repart à 1 chaque année."""
    annee = annee or timezone.localdate().year
    debut = f"{prefixe}{annee}"
    derniers = (
        modele._default_manager.filter(**{f"{champ}__startswith": debut})
        .order_by(f"-{champ}")
        .values_list(champ, flat=True)
    )
    numero = 1
    for code in derniers[:50]:
        suffixe = code[len(debut):]
        if suffixe.isdigit():
            numero = int(suffixe) + 1
            break
    return f"{debut}{numero:03d}"


class ModeleAvecIdentifiantGenere(models.Model):
    """Gère la génération automatique et sûre (retries) de la clé primaire."""

    PREFIXE = ""
    CHAMP_IDENTIFIANT = ""

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if getattr(self, self.CHAMP_IDENTIFIANT):
            return super().save(*args, **kwargs)
        for _ in range(5):
            setattr(
                self,
                self.CHAMP_IDENTIFIANT,
                generer_identifiant(type(self), self.CHAMP_IDENTIFIANT, self.PREFIXE),
            )
            try:
                with transaction.atomic():
                    kwargs["force_insert"] = True
                    return super().save(*args, **kwargs)
            except IntegrityError:
                setattr(self, self.CHAMP_IDENTIFIANT, "")
        raise IntegrityError("Impossible de générer un identifiant unique.")


class TalibeQuerySet(models.QuerySet):
    def actifs(self):
        return self.filter(actif=True)


class Talibe(ModeleAvecIdentifiantGenere):
    """Membre de la Dahira (diagramme de classes §3)."""

    PREFIXE = "TLB"
    CHAMP_IDENTIFIANT = "identifiant_unique"

    identifiant_unique = models.CharField(
        "identifiant unique", max_length=20, primary_key=True, editable=False, blank=True
    )
    prenom = models.CharField("prénom", max_length=50)
    nom = models.CharField(max_length=50, db_index=True)
    adresse = models.CharField(max_length=255, blank=True)
    telephone = models.CharField("téléphone", max_length=20, blank=True, db_index=True)
    date_adhesion = models.DateField("date d'adhésion", default=timezone.localdate)
    statut = models.CharField(
        max_length=20, choices=StatutDahira.choices, default=StatutDahira.MEMBRE, db_index=True
    )
    actif = models.BooleanField(default=True, db_index=True)
    date_creation = models.DateTimeField("date de création", auto_now_add=True)
    date_modification = models.DateTimeField("date de modification", auto_now=True)

    objects = TalibeQuerySet.as_manager()

    class Meta:
        verbose_name = "talibé"
        verbose_name_plural = "talibés"
        ordering = ["nom", "prenom"]
        indexes = [models.Index(fields=["nom", "prenom"])]

    def __str__(self):
        return f"{self.prenom} {self.nom} ({self.identifiant_unique})"

    @property
    def nom_complet(self):
        return f"{self.prenom} {self.nom}"

    # --- Méthodes du diagramme de classes -----------------------------------
    def obtenir_informations(self):
        """TalibeDTO : dictionnaire des informations du talibé."""
        return {
            "identifiant_unique": self.identifiant_unique,
            "prenom": self.prenom,
            "nom": self.nom,
            "adresse": self.adresse,
            "telephone": self.telephone,
            "date_adhesion": self.date_adhesion,
            "statut": self.get_statut_display(),
            "actif": self.actif,
        }

    def modifier_statut(self, nouveau_statut):
        if nouveau_statut not in StatutDahira.values:
            raise ValueError(f"Statut inconnu : {nouveau_statut}")
        self.statut = nouveau_statut
        self.save(update_fields=["statut", "date_modification"])

    def mettre_a_jour(self, donnees):
        champs = {"prenom", "nom", "adresse", "telephone", "date_adhesion", "statut"}
        for cle, valeur in donnees.items():
            if cle in champs:
                setattr(self, cle, valeur)
        self.full_clean()
        self.save()

    def desactiver(self):
        """Suppression logique (UC3) pour conserver l'historique."""
        self.actif = False
        self.save(update_fields=["actif", "date_modification"])

    def reactiver(self):
        self.actif = True
        self.save(update_fields=["actif", "date_modification"])

    def est_actif(self):
        return self.actif
