from django.urls import path

from . import views

app_name = "talibes"

urlpatterns = [
    path("", views.TalibeListView.as_view(), name="liste"),
    path("nouveau/", views.TalibeCreateView.as_view(), name="creer"),
    path("export/", views.TalibeExportView.as_view(), name="export"),
    path("<str:pk>/", views.TalibeDetailView.as_view(), name="fiche"),
    path("<str:pk>/modifier/", views.TalibeUpdateView.as_view(), name="modifier"),
    path("<str:pk>/statut/", views.TalibeStatutView.as_view(), name="statut"),
    path("<str:pk>/supprimer/", views.TalibeDesactiverView.as_view(), name="desactiver"),
    path("<str:pk>/reactiver/", views.TalibeReactiverView.as_view(), name="reactiver"),
]
