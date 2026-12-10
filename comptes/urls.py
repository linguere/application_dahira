from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

app_name = "comptes"

urlpatterns = [
    path("connexion/", views.ConnexionView.as_view(), name="connexion"),
    path("deconnexion/", auth_views.LogoutView.as_view(), name="deconnexion"),
    path("mot-de-passe/", views.ChangementMotDePasseView.as_view(), name="mot_de_passe"),
    path("mot-de-passe/oublie/", views.ReinitialisationView.as_view(), name="reinitialisation"),
    path(
        "mot-de-passe/oublie/envoye/",
        auth_views.PasswordResetDoneView.as_view(template_name="registration/reinitialisation_envoyee.html"),
        name="reinitialisation_envoyee",
    ),
    path(
        "mot-de-passe/reinitialiser/<uidb64>/<token>/",
        views.ReinitialisationConfirmationView.as_view(),
        name="reinitialisation_confirmation",
    ),
    path(
        "mot-de-passe/reinitialiser/termine/",
        auth_views.PasswordResetCompleteView.as_view(template_name="registration/reinitialisation_terminee.html"),
        name="reinitialisation_terminee",
    ),
    # Administration
    path("utilisateurs/", views.UtilisateurListView.as_view(), name="utilisateurs"),
    path("utilisateurs/nouveau/", views.UtilisateurCreateView.as_view(), name="utilisateur_creer"),
    path("utilisateurs/<int:pk>/modifier/", views.UtilisateurUpdateView.as_view(), name="utilisateur_modifier"),
    path("utilisateurs/<int:pk>/role/", views.UtilisateurRoleView.as_view(), name="utilisateur_role"),
    path("utilisateurs/<int:pk>/mot-de-passe/", views.UtilisateurMotDePasseView.as_view(),
         name="utilisateur_mot_de_passe"),
    path("journal/", views.JournalView.as_view(), name="journal"),
    path("sauvegardes/", views.SauvegardesView.as_view(), name="sauvegardes"),
    path("sauvegardes/restaurer/", views.RestaurerView.as_view(), name="restaurer"),
    path("sauvegardes/<str:nom>/", views.TelechargerSauvegardeView.as_view(), name="sauvegarde_telecharger"),
]
