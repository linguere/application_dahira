"""Documents PDF : certificat Hafiz (genererCertificat) et attestation de
récompense (genererAttestation)."""

from io import BytesIO

from django.http import HttpResponse
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import cm
from reportlab.pdfgen import canvas

from statistiques.exports import NOM_ORGANISATION


def _document(titre, lignes, nom_fichier):
    tampon = BytesIO()
    largeur, hauteur = landscape(A4)
    c = canvas.Canvas(tampon, pagesize=(largeur, hauteur))
    c.setTitle(titre)
    vert = colors.HexColor("#1b5e20")
    c.setStrokeColor(vert)
    c.setLineWidth(4)
    c.rect(1 * cm, 1 * cm, largeur - 2 * cm, hauteur - 2 * cm)
    c.setLineWidth(1)
    c.rect(1.3 * cm, 1.3 * cm, largeur - 2.6 * cm, hauteur - 2.6 * cm)
    c.setFillColor(vert)
    c.setFont("Helvetica-Bold", 20)
    c.drawCentredString(largeur / 2, hauteur - 3 * cm, NOM_ORGANISATION)
    c.setFont("Helvetica-Bold", 30)
    c.drawCentredString(largeur / 2, hauteur - 5 * cm, titre)
    c.setFillColor(colors.black)
    y = hauteur - 7.5 * cm
    for taille, texte in lignes:
        c.setFont("Helvetica-Bold" if taille >= 18 else "Helvetica", taille)
        c.drawCentredString(largeur / 2, y, texte)
        y -= taille * 0.06 * cm * 10
    c.setFont("Helvetica-Oblique", 10)
    c.drawString(2 * cm, 2 * cm, f"Délivré le {timezone.localdate():%d/%m/%Y}")
    c.drawRightString(largeur - 2 * cm, 2 * cm, "Signature et cachet")
    c.showPage()
    c.save()
    reponse = HttpResponse(tampon.getvalue(), content_type="application/pdf")
    reponse["Content-Disposition"] = f'inline; filename="{nom_fichier}"'
    return reponse


def reponse_certificat(memorisation):
    eleve = memorisation.eleve
    lignes = [
        (14, "Il est certifié que l'élève"),
        (22, eleve.nom_complet.upper()),
        (12, f"Code personnel : {eleve.code_personnel} — né(e) le {eleve.date_naissance:%d/%m/%Y}"
             + (f" à {eleve.lieu_naissance}" if eleve.lieu_naissance else "")),
        (14, f"a achevé la mémorisation complète du Saint Coran le {memorisation.date_achevement:%d/%m/%Y}"),
        (16, "et porte désormais le titre honorifique de HAFIZ."),
    ]
    if memorisation.validee_par:
        date_val = f" le {memorisation.date_validation:%d/%m/%Y}" if memorisation.date_validation else ""
        lignes.append((12, f"Validé par Oustaz {memorisation.validee_par.nom_complet}{date_val}"))
    return _document("Certificat de Hafiz", lignes, f"certificat-hafiz-{eleve.code_personnel}.pdf")


def reponse_attestation(recompense):
    eleve = recompense.eleve
    lignes = [
        (14, "Une distinction est décernée à"),
        (22, eleve.nom_complet.upper()),
        (12, f"Code personnel : {eleve.code_personnel}"),
        (16, f"Récompense : {recompense.get_type_recompense_display()}"),
    ]
    if recompense.mention:
        lignes.append((14, f"Mention : {recompense.mention}"))
    if recompense.description:
        lignes.append((12, recompense.description[:120]))
    lignes.append((12, f"Attribuée le {recompense.date_attribution:%d/%m/%Y}"))
    return _document("Attestation de récompense", lignes, f"attestation-{recompense.pk}.pdf")
