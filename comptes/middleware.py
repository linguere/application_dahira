"""Mémorise l'utilisateur et l'IP de la requête courante pour le journal d'audit."""

import threading

_local = threading.local()


def utilisateur_courant():
    return getattr(_local, "utilisateur", None)


def ip_courante():
    return getattr(_local, "ip", None)


def ip_de_la_requete(request):
    transmis = request.META.get("HTTP_X_FORWARDED_FOR")
    if transmis:
        return transmis.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


class UtilisateurCourantMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        _local.utilisateur = user if user is not None and user.is_authenticated else None
        _local.ip = ip_de_la_requete(request)
        try:
            return self.get_response(request)
        finally:
            _local.utilisateur = None
            _local.ip = None
