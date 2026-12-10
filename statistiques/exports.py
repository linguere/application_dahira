"""Exports Excel (openpyxl) et PDF (reportlab) : UC8, UC17, UC43, UC44."""

from io import BytesIO

from django.http import HttpResponse
from django.utils import timezone
from django.utils.text import slugify
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

NOM_ORGANISATION = "Dahira Ansaroudine Linguère"
VERT = colors.HexColor("#1b5e20")


def _valeur(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "Oui" if v else "Non"
    return v


def _nom_fichier(titre, extension):
    return f"{slugify(titre)}-{timezone.localdate():%Y%m%d}.{extension}"


def classeur_excel(feuilles):
    """feuilles : liste de (titre, entetes, lignes). Retourne les octets du .xlsx."""
    classeur = Workbook()
    classeur.remove(classeur.active)
    for titre, entetes, lignes in feuilles:
        feuille = classeur.create_sheet(title=titre[:31])
        feuille.append(list(entetes))
        for cellule in feuille[1]:
            cellule.font = Font(bold=True, color="FFFFFF")
            cellule.fill = PatternFill("solid", fgColor="1B5E20")
            cellule.alignment = Alignment(horizontal="center")
        for ligne in lignes:
            feuille.append([_valeur(v) for v in ligne])
        for index, entete in enumerate(entetes, start=1):
            largeur = max([len(str(entete))] + [len(str(_valeur(l[index - 1]))) for l in lignes] or [10])
            feuille.column_dimensions[get_column_letter(index)].width = min(largeur + 2, 50)
        feuille.freeze_panes = "A2"
    tampon = BytesIO()
    classeur.save(tampon)
    return tampon.getvalue()


def reponse_excel(titre, entetes, lignes, feuilles_supplementaires=()):
    contenu = classeur_excel([(titre, entetes, lignes), *feuilles_supplementaires])
    reponse = HttpResponse(
        contenu, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    reponse["Content-Disposition"] = f'attachment; filename="{_nom_fichier(titre, "xlsx")}"'
    return reponse


def _tableau(entetes, lignes, largeur_disponible):
    styles = getSampleStyleSheet()
    style_cellule = styles["BodyText"].clone("cellule", fontSize=8, leading=10)
    donnees = [[Paragraph(f"<b>{e}</b>", style_cellule) for e in entetes]]
    for ligne in lignes:
        donnees.append([Paragraph(str(_valeur(v)), style_cellule) for v in ligne])
    tableau = Table(donnees, repeatRows=1, colWidths=[largeur_disponible / max(len(entetes), 1)] * len(entetes))
    tableau.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), VERT),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.3, colors.grey),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f1f8e9")]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ])
    )
    return tableau


def document_pdf(titre, sections, sous_titre="", paysage=True):
    """sections : liste de (intitulé, entetes, lignes) ou (intitulé, texte)."""
    tampon = BytesIO()
    taille = landscape(A4) if paysage else A4
    doc = SimpleDocTemplate(
        tampon, pagesize=taille, leftMargin=1.5 * cm, rightMargin=1.5 * cm,
        topMargin=1.5 * cm, bottomMargin=1.5 * cm, title=titre,
    )
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(NOM_ORGANISATION, styles["Title"]),
        Paragraph(titre, styles["Heading2"]),
    ]
    if sous_titre:
        elements.append(Paragraph(sous_titre, styles["Italic"]))
    elements.append(Paragraph(f"Édité le {timezone.localtime():%d/%m/%Y à %H:%M}", styles["Normal"]))
    elements.append(Spacer(1, 0.5 * cm))
    for section in sections:
        if len(section) == 2:
            intitule, texte = section
            if intitule:
                elements.append(Paragraph(intitule, styles["Heading3"]))
            for paragraphe in str(texte).split("\n"):
                elements.append(Paragraph(paragraphe, styles["Normal"]))
        else:
            intitule, entetes, lignes = section
            if intitule:
                elements.append(Paragraph(intitule, styles["Heading3"]))
            if lignes:
                elements.append(_tableau(entetes, lignes, doc.width))
            else:
                elements.append(Paragraph("Aucune donnée.", styles["Italic"]))
        elements.append(Spacer(1, 0.4 * cm))
    doc.build(elements)
    return tampon.getvalue()


def reponse_pdf(titre, sections, sous_titre="", paysage=True, inline=False):
    contenu = document_pdf(titre, sections, sous_titre=sous_titre, paysage=paysage)
    reponse = HttpResponse(contenu, content_type="application/pdf")
    mode = "inline" if inline else "attachment"
    reponse["Content-Disposition"] = f'{mode}; filename="{_nom_fichier(titre, "pdf")}"'
    return reponse


def reponse_tableau(format_export, titre, entetes, lignes, sous_titre=""):
    if format_export == "pdf":
        return reponse_pdf(titre, [("", entetes, lignes)], sous_titre=sous_titre)
    return reponse_excel(titre, entetes, lignes)
