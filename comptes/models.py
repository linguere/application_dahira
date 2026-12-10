from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models


class Role(models.TextChoices):
    """Acteurs du système (cf. diagramme de cas d'utilisation, §2)."""

    ADMINISTRATEUR = "ADMIN", "Administrateur"
    SECRETAIRE = "SECRETAIRE", "Secrétaire"
    OUSTAZ = "OUSTAZ", "Oustaz"
    CONSULTANT = "CONSULTANT", "Consultant"


class Utilisateur(AbstractUser):
    """Compte utilisateur de l'application, porteur d'un rôle (UC49, UC50)."""

    role = models.CharField(
        "rôle", max_length=20, choices=Role.choices, default=Role.CONSULTANT
    )
    oustaz = models.OneToOneField(
        "daara.Oustaz",
        verbose_name="fiche Oustaz liée",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="compte",
        help_text="Pour un utilisateur de rôle Oustaz : l'enseignant correspondant.",
    )

    class Meta:
        verbose_name = "utilisateur"
        verbose_name_plural = "utilisateurs"
        ordering = ["username"]

    def __str__(self):
        nom = self.get_full_name()
        return f"{nom} ({self.username})" if nom else self.username

    # --- Raccourcis de rôle -------------------------------------------------
    @property
    def est_administrateur(self):
        return self.is_superuser or self.role == Role.ADMINISTRATEUR

    @property
    def est_secretaire(self):
        return self.role == Role.SECRETAIRE

    @property
    def est_oustaz(self):
        return self.role == Role.OUSTAZ

    @property
    def est_consultant(self):
        return self.role == Role.CONSULTANT

    def a_role(self, *roles):
        """Vrai si l'utilisateur possède l'un des rôles donnés.

        Un administrateur (ou superutilisateur) a accès à toutes les
        fonctionnalités (cf. §2 : « Accès à toutes les fonctionnalités »).
        """
        if not self.is_authenticated or not self.is_active:
            return False
        return self.est_administrateur or self.role in roles


class JournalAudit(models.Model):
    """Journal d'audit : connexions, modifications de données, erreurs (UC51)."""

    class Action(models.TextChoices):
        CONNEXION = "CONNEXION", "Connexion"
        DECONNEXION = "DECONNEXION", "Déconnexion"
        ECHEC_CONNEXION = "ECHEC_CONNEXION", "Échec de connexion"
        CREATION = "CREATION", "Création"
        MODIFICATION = "MODIFICATION", "Modification"
        SUPPRESSION = "SUPPRESSION", "Suppression"
        DESACTIVATION = "DESACTIVATION", "Désactivation"
        EXPORT = "EXPORT", "Export"
        SAUVEGARDE = "SAUVEGARDE", "Sauvegarde"
        RESTAURATION = "RESTAURATION", "Restauration"
        ERREUR = "ERREUR", "Erreur système"

    date = models.DateTimeField(auto_now_add=True, db_index=True)
    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="journaux",
    )
    nom_utilisateur = models.CharField(max_length=150, blank=True)
    action = models.CharField(max_length=20, choices=Action.choices, db_index=True)
    type_objet = models.CharField("type d'objet", max_length=100, blank=True)
    id_objet = models.CharField("identifiant de l'objet", max_length=100, blank=True)
    representation = models.CharField("objet", max_length=255, blank=True)
    details = models.TextField(blank=True)
    adresse_ip = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        verbose_name = "entrée du journal d'audit"
        verbose_name_plural = "journal d'audit"
        ordering = ["-date"]
        indexes = [models.Index(fields=["type_objet", "id_objet"])]

    def __str__(self):
        return f"{self.date:%d/%m/%Y %H:%M} - {self.get_action_display()} - {self.representation}"
