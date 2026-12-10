from django import template

register = template.Library()


@register.filter
def a_role(user, roles):
    """Usage : {% if user|a_role:"ADMIN,SECRETAIRE" %}"""
    if not getattr(user, "is_authenticated", False):
        return False
    return user.a_role(*[r.strip() for r in roles.split(",") if r.strip()])


@register.simple_tag(takes_context=True)
def url_avec_page(context, page):
    """Conserve les filtres de la requête en changeant le numéro de page."""
    params = context["request"].GET.copy()
    params["page"] = page
    return "?" + params.urlencode()


@register.filter
def duree(jours):
    """Formate un nombre de jours en « x an(s) y mois »."""
    try:
        jours = int(jours)
    except (TypeError, ValueError):
        return ""
    ans, reste = divmod(jours, 365)
    mois = reste // 30
    morceaux = []
    if ans:
        morceaux.append(f"{ans} an{'s' if ans > 1 else ''}")
    if mois:
        morceaux.append(f"{mois} mois")
    return " ".join(morceaux) or f"{jours} jour{'s' if jours > 1 else ''}"
