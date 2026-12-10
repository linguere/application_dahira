from django.apps import AppConfig


class ComptesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "comptes"
    verbose_name = "Comptes et administration"

    def ready(self):
        from . import signals  # noqa: F401
        from .audit import suivre_modele

        suivre_modele(self.get_model("Utilisateur"))
