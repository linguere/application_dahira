from django.urls import path

from . import views

app_name = "daara"

urlpatterns = [
    # Élèves
    path("eleves/", views.EleveListView.as_view(), name="eleves"),
    path("eleves/nouveau/", views.EleveCreateView.as_view(), name="eleve_creer"),
    path("eleves/export/", views.EleveExportView.as_view(), name="eleves_export"),
    path("mes-eleves/", views.MesElevesView.as_view(), name="mes_eleves"),
    path("eleves/<str:pk>/", views.EleveDetailView.as_view(), name="eleve_fiche"),
    path("eleves/<str:pk>/modifier/", views.EleveUpdateView.as_view(), name="eleve_modifier"),
    path("eleves/<str:pk>/desactiver/", views.EleveDesactiverView.as_view(), name="eleve_desactiver"),
    path("eleves/<str:pk>/reactiver/", views.EleveReactiverView.as_view(), name="eleve_reactiver"),
    path("eleves/<str:pk>/niveau/", views.EleveChangerNiveauView.as_view(), name="eleve_niveau"),
    path("eleves/<str:pk>/affecter/", views.EleveAffecterOustazView.as_view(), name="eleve_affecter"),
    path("eleves/<str:pk>/progression/", views.EleveProgressionView.as_view(), name="eleve_progression"),
    path("eleves/<str:pk>/memorisation/", views.MemorisationCreateView.as_view(), name="memorisation_creer"),
    path("affectations/<int:pk>/terminer/", views.AffectationTerminerView.as_view(), name="affectation_terminer"),
    # Mémorisation & récompenses
    path("hafiz/", views.HafizListView.as_view(), name="hafiz"),
    path("memorisations/<int:pk>/valider/", views.MemorisationValiderView.as_view(), name="memorisation_valider"),
    path("memorisations/<int:pk>/certificat/", views.CertificatHafizView.as_view(), name="certificat"),
    path("recompenses/", views.RecompenseListView.as_view(), name="recompenses"),
    path("recompenses/nouvelle/", views.RecompenseCreateView.as_view(), name="recompense_creer"),
    path("recompenses/<int:pk>/attestation/", views.AttestationRecompenseView.as_view(), name="attestation"),
    # Oustaz
    path("oustaz/", views.OustazListView.as_view(), name="oustaz"),
    path("oustaz/nouveau/", views.OustazCreateView.as_view(), name="oustaz_creer"),
    path("oustaz/charge/", views.ChargeTravailView.as_view(), name="charge"),
    path("oustaz/<str:pk>/", views.OustazDetailView.as_view(), name="oustaz_fiche"),
    path("oustaz/<str:pk>/modifier/", views.OustazUpdateView.as_view(), name="oustaz_modifier"),
    path("oustaz/<str:pk>/desactiver/", views.OustazDesactiverView.as_view(), name="oustaz_desactiver"),
    path("oustaz/<str:pk>/reactiver/", views.OustazReactiverView.as_view(), name="oustaz_reactiver"),
    # Niveaux
    path("niveaux/", views.NiveauListView.as_view(), name="niveaux"),
    path("niveaux/nouveau/", views.NiveauCreateView.as_view(), name="niveau_creer"),
    path("niveaux/<str:pk>/modifier/", views.NiveauUpdateView.as_view(), name="niveau_modifier"),
    path("niveaux/<str:pk>/supprimer/", views.NiveauSupprimerView.as_view(), name="niveau_supprimer"),
]
