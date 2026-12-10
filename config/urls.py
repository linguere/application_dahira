from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "Administration - Dahira Ansaroudine Linguère"
admin.site.site_title = "Dahira Ansaroudine Linguère"
admin.site.index_title = "Gestion technique"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("comptes/", include("comptes.urls")),
    path("talibes/", include("talibes.urls")),
    path("daara/", include("daara.urls")),
    path("", include("statistiques.urls")),
]
