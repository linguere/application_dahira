from django.apps import AppConfig


class DaaraConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "daara"
    verbose_name = "Gestion du Daara"

    def ready(self):
        from comptes.audit import suivre_modele

        for nom in (
            "NiveauEtude", "Oustaz", "Eleve", "AffectationEleveOustaz",
            "MemorisationCoran", "Recompense",
        ):
            suivre_modele(self.get_model(nom))
