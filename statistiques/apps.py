from django.apps import AppConfig


class StatistiquesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "statistiques"
    verbose_name = "Statistiques et rapports"

    def ready(self):
        from django.apps import apps
        from django.db.models.signals import post_delete, post_save

        from .services import invalider_cache_statistiques

        for label in ("talibes.Talibe", "daara.Eleve", "daara.Oustaz", "daara.MemorisationCoran",
                      "daara.AffectationEleveOustaz", "daara.NiveauEtude"):
            modele = apps.get_model(label)
            post_save.connect(invalider_cache_statistiques, sender=modele, dispatch_uid=f"stats_{label}")
            post_delete.connect(invalider_cache_statistiques, sender=modele, dispatch_uid=f"stats_d_{label}")
