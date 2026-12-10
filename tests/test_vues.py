from django.urls import reverse

from comptes.models import JournalAudit, Role, Utilisateur
from daara.models import Eleve, MemorisationCoran
from talibes.models import Talibe

from .base import MDP, DonneesDeBase


class AuthentificationTests(DonneesDeBase):
    def test_redirection_vers_connexion(self):
        r = self.client.get(reverse("statistiques:dashboard"))
        self.assertRedirects(r, reverse("comptes:connexion") + "?next=/")

    def test_connexion_redirige_selon_role(self):
        r = self.client.post(reverse("comptes:connexion"), {"username": "admin", "password": MDP})
        self.assertRedirects(r, reverse("statistiques:dashboard"))
        self.client.logout()
        r = self.client.post(reverse("comptes:connexion"), {"username": "oustaz", "password": MDP})
        self.assertRedirects(r, reverse("daara:mes_eleves"))
        self.assertTrue(JournalAudit.objects.filter(action=JournalAudit.Action.CONNEXION).exists())

    def test_echec_connexion_journalise(self):
        self.client.post(reverse("comptes:connexion"), {"username": "admin", "password": "faux"})
        self.assertTrue(JournalAudit.objects.filter(action=JournalAudit.Action.ECHEC_CONNEXION).exists())

    def test_changement_mot_de_passe_deconnecte(self):
        self.client.force_login(self.secretaire)
        nouveau = "Nouveau-MotDePasse-2026"
        r = self.client.post(reverse("comptes:mot_de_passe"), {
            "old_password": MDP, "new_password1": nouveau, "new_password2": nouveau,
        })
        self.assertRedirects(r, reverse("comptes:connexion"))
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertTrue(self.client.login(username="secretaire", password=nouveau))


class PermissionsTests(DonneesDeBase):
    def acces(self, utilisateur, url, attendu):
        self.client.force_login(utilisateur)
        r = self.client.get(url)
        self.assertEqual(r.status_code, attendu, f"{utilisateur.username} → {url}")

    def test_matrice_droits(self):
        e = self.eleve.pk
        cas = [
            (reverse("statistiques:dashboard"), {"admin": 200, "secretaire": 200, "oustaz": 200, "consultant": 200}),
            (reverse("talibes:liste"), {"admin": 200, "secretaire": 200, "oustaz": 403, "consultant": 200}),
            (reverse("talibes:creer"), {"admin": 200, "secretaire": 200, "oustaz": 403, "consultant": 403}),
            (reverse("daara:eleves"), {"admin": 200, "secretaire": 200, "oustaz": 200, "consultant": 200}),
            (reverse("daara:eleve_fiche", args=[e]), {"admin": 200, "secretaire": 200, "oustaz": 200, "consultant": 403}),
            (reverse("daara:eleve_creer"), {"admin": 200, "secretaire": 200, "oustaz": 403, "consultant": 403}),
            (reverse("daara:eleve_desactiver", args=[e]), {"admin": 200, "secretaire": 403, "oustaz": 403, "consultant": 403}),
            (reverse("daara:eleve_progression", args=[e]), {"admin": 200, "secretaire": 403, "oustaz": 200, "consultant": 403}),
            (reverse("daara:oustaz_creer"), {"admin": 200, "secretaire": 403, "oustaz": 403, "consultant": 403}),
            (reverse("daara:charge"), {"admin": 200, "secretaire": 403, "oustaz": 403, "consultant": 403}),
            (reverse("daara:hafiz"), {"admin": 200, "secretaire": 200, "oustaz": 200, "consultant": 200}),
            (reverse("daara:recompense_creer"), {"admin": 200, "secretaire": 403, "oustaz": 403, "consultant": 403}),
            (reverse("daara:niveaux"), {"admin": 200, "secretaire": 200, "oustaz": 200, "consultant": 200}),
            (reverse("daara:niveau_creer"), {"admin": 200, "secretaire": 403, "oustaz": 403, "consultant": 403}),
            (reverse("statistiques:talibes"), {"admin": 200, "secretaire": 403, "oustaz": 403, "consultant": 200}),
            (reverse("statistiques:rapport_mensuel"), {"admin": 200, "secretaire": 403, "oustaz": 403, "consultant": 200}),
            (reverse("statistiques:rapport_personnalise"), {"admin": 200, "secretaire": 403, "oustaz": 403, "consultant": 403}),
            (reverse("comptes:utilisateurs"), {"admin": 200, "secretaire": 403, "oustaz": 403, "consultant": 403}),
            (reverse("comptes:journal"), {"admin": 200, "secretaire": 403, "oustaz": 403, "consultant": 403}),
            (reverse("comptes:sauvegardes"), {"admin": 200, "secretaire": 403, "oustaz": 403, "consultant": 403}),
        ]
        utilisateurs = {u.username: u for u in (self.admin, self.secretaire, self.user_oustaz, self.consultant)}
        for url, attendus in cas:
            for nom, code in attendus.items():
                self.acces(utilisateurs[nom], url, code)

    def test_oustaz_limite_a_ses_eleves(self):
        self.acces(self.user_oustaz2, reverse("daara:memorisation_creer", args=[self.eleve.pk]), 403)
        self.acces(self.user_oustaz, reverse("daara:memorisation_creer", args=[self.eleve.pk]), 200)


class ParcoursTests(DonneesDeBase):
    def test_creer_talibe_puis_exporter(self):
        self.client.force_login(self.secretaire)
        r = self.client.post(reverse("talibes:creer"), {
            "prenom": "Awa", "nom": "Sow", "adresse": "Linguère", "telephone": "770000001",
            "date_adhesion": "2025-01-01", "statut": "ZIKR",
        })
        t = Talibe.objects.get(nom="Sow")
        self.assertRedirects(r, reverse("talibes:fiche", args=[t.pk]))
        r = self.client.get(reverse("talibes:liste"), {"statut": "ZIKR", "q": "sow"})
        self.assertContains(r, t.identifiant_unique)
        for fmt, type_mime in (("xlsx", "spreadsheetml"), ("pdf", "application/pdf")):
            r = self.client.get(reverse("talibes:export"), {"format": fmt})
            self.assertEqual(r.status_code, 200)
            self.assertIn(type_mime, r["Content-Type"])

    def test_suppression_talibe_logique(self):
        t = Talibe.objects.create(prenom="Awa", nom="Sow")
        self.client.force_login(self.admin)
        self.client.post(reverse("talibes:desactiver", args=[t.pk]))
        t.refresh_from_db()
        self.assertFalse(t.actif)

    def test_inscription_eleve(self):
        self.client.force_login(self.secretaire)
        r = self.client.post(reverse("daara:eleve_creer"), {
            "prenom": "Fatou", "nom": "Diallo", "date_naissance": "2015-03-01", "contact_tuteur": "771234567",
            "date_inscription": "2025-01-10", "niveau": self.n1.pk, "oustaz_initial": self.oustaz2.pk,
        })
        eleve = Eleve.objects.get(nom="Diallo")
        self.assertRedirects(r, reverse("daara:eleve_fiche", args=[eleve.pk]))
        self.assertEqual(eleve.obtenir_oustaz_actuel(), self.oustaz2)

    def test_inscription_eleve_trop_jeune(self):
        self.client.force_login(self.secretaire)
        r = self.client.post(reverse("daara:eleve_creer"), {
            "prenom": "Bébé", "nom": "Diallo", "date_naissance": "2023-03-01", "contact_tuteur": "771234567",
            "date_inscription": "2025-01-10", "niveau": self.n1.pk,
        })
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Eleve.objects.filter(prenom="Bébé").exists())

    def test_affectation_et_changement_de_niveau(self):
        self.client.force_login(self.secretaire)
        self.client.post(reverse("daara:eleve_affecter", args=[self.eleve.pk]),
                         {"oustaz": self.oustaz2.pk, "date_debut": "2024-09-01"})
        self.assertEqual(self.eleve.obtenir_oustaz_actuel(), self.oustaz2)
        self.client.post(reverse("daara:eleve_niveau", args=[self.eleve.pk]),
                         {"nouveau_niveau": self.n2.pk, "date_changement": "2024-10-01"})
        self.eleve.refresh_from_db()
        self.assertEqual(self.eleve.niveau, self.n2)

    def test_oustaz_enregistre_memorisation_auto_validee(self):
        self.client.force_login(self.user_oustaz)
        r = self.client.post(reverse("daara:memorisation_creer", args=[self.eleve.pk]), {
            "date_achevement": "2025-06-01", "observations": "Excellent", "creer_recompense": "on",
            "mention": "Très bien",
        })
        self.assertRedirects(r, reverse("daara:eleve_fiche", args=[self.eleve.pk]))
        m = MemorisationCoran.objects.get(eleve=self.eleve)
        self.assertEqual(m.validee_par, self.oustaz1)
        self.assertEqual(m.recompenses.count(), 1)
        r = self.client.get(reverse("daara:certificat", args=[m.pk]))
        self.assertEqual(r["Content-Type"], "application/pdf")

    def test_pages_principales_admin(self):
        self.client.force_login(self.admin)
        pages = [
            reverse("statistiques:dashboard"), reverse("statistiques:daara"),
            reverse("statistiques:rapport_mensuel") + "?mois=2024-01",
            reverse("statistiques:rapport_personnalise") + "?sections=synthese&sections=eleves&sections=charge&format=html",
            reverse("daara:oustaz"), reverse("daara:oustaz_fiche", args=[self.oustaz1.pk]),
            reverse("daara:recompenses"), reverse("daara:mes_eleves"),
            reverse("daara:eleves_export") + "?format=pdf",
        ]
        for url in pages:
            self.assertEqual(self.client.get(url).status_code, 200, url)
        r = self.client.get(reverse("statistiques:rapport_mensuel"), {"mois": "2024-01", "format": "pdf"})
        self.assertEqual(r["Content-Type"], "application/pdf")
        r = self.client.get(reverse("statistiques:rapport_personnalise"),
                            {"sections": ["synthese", "eleves"], "format": "xlsx"})
        self.assertIn("spreadsheetml", r["Content-Type"])

    def test_gestion_utilisateur_et_role(self):
        self.client.force_login(self.admin)
        r = self.client.post(reverse("comptes:utilisateur_creer"), {
            "username": "nouveau", "first_name": "N", "last_name": "U", "email": "n@example.com",
            "role": Role.SECRETAIRE, "password1": "Un-Mot-De-Passe-99", "password2": "Un-Mot-De-Passe-99",
        })
        self.assertRedirects(r, reverse("comptes:utilisateurs"))
        u = Utilisateur.objects.get(username="nouveau")
        r = self.client.post(reverse("comptes:utilisateur_role", args=[u.pk]), {"role": Role.OUSTAZ})
        self.assertEqual(r.status_code, 200)  # fiche Oustaz exigée
        from daara.models import Oustaz

        nouvel_oustaz = Oustaz.objects.create(prenom="Cheikh", nom="Sarr")
        self.client.post(reverse("comptes:utilisateur_role", args=[u.pk]),
                         {"role": Role.OUSTAZ, "oustaz": nouvel_oustaz.pk})
        u.refresh_from_db()
        self.assertEqual(u.role, Role.OUSTAZ)


class SauvegardeTests(DonneesDeBase):
    def test_sauvegarde_et_restauration(self):
        import tempfile

        from django.test import override_settings

        with tempfile.TemporaryDirectory() as dossier, override_settings(SAUVEGARDES_DIR=dossier):
            self.client.force_login(self.admin)
            self.client.post(reverse("comptes:sauvegardes"))
            from comptes.sauvegardes import lister_sauvegardes

            fichiers = lister_sauvegardes()
            self.assertEqual(len(fichiers), 1)
            Talibe.objects.create(prenom="Temp", nom="Orary")
            eleve_pk = self.eleve.pk
            Eleve.objects.filter(pk=eleve_pk).update(prenom="Modifié")
            r = self.client.post(reverse("comptes:restaurer"), {"nom": fichiers[0].name, "confirmation": "on"})
            self.assertRedirects(r, reverse("comptes:sauvegardes"))
            self.assertEqual(Eleve.objects.get(pk=eleve_pk).prenom, "Modou")
            self.assertTrue(JournalAudit.objects.filter(action=JournalAudit.Action.RESTAURATION).exists())
            r = self.client.get(reverse("comptes:sauvegarde_telecharger", args=["passwd"]))
            self.assertEqual(r.status_code, 404)
