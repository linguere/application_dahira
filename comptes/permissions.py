"""Contrôle d'accès par rôle, conforme à la matrice acteurs / cas d'utilisation."""

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied

from .models import Role

ADMIN = Role.ADMINISTRATEUR
SECRETAIRE = Role.SECRETAIRE
OUSTAZ = Role.OUSTAZ
CONSULTANT = Role.CONSULTANT
TOUS = (ADMIN, SECRETAIRE, OUSTAZ, CONSULTANT)


class RoleRequisMixin(LoginRequiredMixin):
    """Restreint une vue aux rôles listés dans `roles_autorises`.

    L'administrateur a toujours accès (voir Utilisateur.a_role).
    """

    roles_autorises = TOUS

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not request.user.a_role(*self.roles_autorises):
            raise PermissionDenied("Vous n'avez pas les droits nécessaires pour cette action.")
        return super().dispatch(request, *args, **kwargs)


def role_requis(*roles):
    """Équivalent décorateur de RoleRequisMixin pour les vues fonctions."""

    def decorateur(vue):
        from functools import wraps

        from django.contrib.auth.decorators import login_required

        @wraps(vue)
        @login_required
        def wrapper(request, *args, **kwargs):
            if not request.user.a_role(*roles):
                raise PermissionDenied("Vous n'avez pas les droits nécessaires pour cette action.")
            return vue(request, *args, **kwargs)

        return wrapper

    return decorateur
