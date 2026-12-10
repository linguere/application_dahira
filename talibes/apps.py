from django.apps import AppConfig


class TalibesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "talibes"
    verbose_name = "Gestion des talibés (Dahira)"

    def ready(self):
        from comptes.audit import suivre_modele

        suivre_modele(self.get_model("Talibe"))
