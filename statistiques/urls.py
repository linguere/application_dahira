from django.urls import path

from . import views

app_name = "statistiques"

urlpatterns = [
    path("", views.DashboardView.as_view(), name="dashboard"),
    path("statistiques/talibes/", views.StatistiquesTalibesView.as_view(), name="talibes"),
    path("statistiques/daara/", views.StatistiquesDaaraView.as_view(), name="daara"),
    path("rapports/mensuel/", views.RapportMensuelView.as_view(), name="rapport_mensuel"),
    path("rapports/personnalise/", views.RapportPersonnaliseView.as_view(), name="rapport_personnalise"),
]
