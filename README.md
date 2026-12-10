# Dahira Ansaroudine Linguère — Application de gestion Dahira et Daara

Application web **Django 5.2 (LTS)** + **MySQL** qui centralise la gestion des talibés de la
Dahira et des élèves du Daara (école coranique) : inscriptions, niveaux, affectations aux
Oustaz, mémorisation du Coran, récompenses, statistiques et rapports.

Elle implémente le *Diagramme de Classes* et le *Diagramme de Cas d'Utilisation* (v1.0, octobre 2025).

## Installation

Prérequis : Python 3.10+, un serveur MySQL 8 (ou MariaDB 10.5+) et les en-têtes du client MySQL
(`sudo apt install libmysqlclient-dev pkg-config` sous Debian/Ubuntu) pour `mysqlclient`.

```bash
python -m venv venv && source venv/bin/activate     # Windows : venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                  # puis renseigner les accès MySQL
```

Créer la base et l'utilisateur MySQL :

```sql
CREATE DATABASE dahira CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'dahira'@'localhost' IDENTIFIED BY 'mot-de-passe-mysql';
GRANT ALL PRIVILEGES ON dahira.* TO 'dahira'@'localhost';
GRANT ALL PRIVILEGES ON test_dahira.* TO 'dahira'@'localhost';   -- pour les tests
```

Puis :

```bash
python manage.py migrate
python manage.py initialiser_niveaux      # crée les 8 niveaux d'exemple (Alphabet → Hafiz)
python manage.py createsuperuser          # premier administrateur
python manage.py runserver
```

Ouvrir http://127.0.0.1:8000/ et se connecter. Le superutilisateur a le rôle Administrateur.

## Configuration (variables d'environnement)

Toutes les valeurs sont lues depuis l'environnement ou depuis le fichier `.env` (voir `.env.example`).

| Variable | Rôle | Défaut |
|---|---|---|
| `DJANGO_SECRET_KEY` | Clé secrète Django | valeur de dév. à changer |
| `DJANGO_DEBUG` | Mode debug | `False` |
| `DJANGO_ALLOWED_HOSTS` | Hôtes autorisés (séparés par des virgules) | `localhost,127.0.0.1` |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | Connexion MySQL | `dahira`, `dahira`, vide, `127.0.0.1`, `3306` |
| `DB_ENGINE` | `mysql` (défaut) ou `sqlite` pour un essai rapide sans serveur MySQL | `mysql` |
| `SAUVEGARDES_DIR` | Dossier des sauvegardes | `./sauvegardes` |
| `EMAIL_*` | Envoi des e-mails de réinitialisation de mot de passe | console |

## Organisation du code

| Application | Contenu |
|---|---|
| `comptes` | Utilisateur et rôles, authentification, gestion des utilisateurs, journal d'audit, sauvegardes |
| `talibes` | `Talibe`, énumération `StatutDahira` |
| `daara` | `NiveauEtude`, `Eleve`, `Oustaz`, `AffectationEleveOustaz`, `MemorisationCoran`, `Recompense`, `HistoriqueNiveau` ; logique métier dans `daara/services.py` |
| `statistiques` | Classe utilitaire `Statistiques`, tableau de bord, rapports, exports Excel/PDF |

Bootstrap 5.3 est fourni localement (`static/vendor/bootstrap`) : l'application fonctionne sans accès internet.

## Rôles et droits

| Fonctionnalité | Admin | Secrétaire | Oustaz | Consultant |
|---|:-:|:-:|:-:|:-:|
| Talibés : créer, modifier, statut, exporter (UC1, 2, 5, 8) | ✓ | ✓ | | |
| Talibés : supprimer (désactivation) (UC3) | ✓ | | | |
| Talibés : rechercher, fiche, lister (UC4, 6, 7) | ✓ | ✓ | | ✓ |
| Élèves : inscrire, modifier, niveau, exporter (UC9, 10, 14, 15, 17) | ✓ | ✓ | | |
| Élèves : désactiver (UC11) | ✓ | | | |
| Élèves : fiche (UC12) | ✓ | ✓ | ✓ | |
| Élèves : rechercher (UC13) | ✓ | ✓ | ✓ | ✓ |
| Élèves : progression (UC16) | ✓ | | ✓ | |
| Oustaz : créer, modifier, désactiver (UC18…) | ✓ | | | |
| Oustaz : lister, fiche ; affecter un élève (UC22, 23) | ✓ | ✓ | | |
| Charge de travail (UC26) | ✓ | | | |
| Mémorisation : enregistrer, valider (UC27, 28) | ✓ | | ✓ (ses élèves) | |
| Liste des Hafiz (UC29), niveaux (UC48), tableau de bord (UC34) | ✓ | ✓ | ✓ | ✓ |
| Attribuer une récompense (UC31) | ✓ | | | |
| Statistiques, rapport mensuel (UC35, 40) | ✓ | | | ✓ |
| Rapport personnalisé PDF/Excel (UC42-44) | ✓ | | | |
| Niveaux : créer, modifier (UC45…) | ✓ | | | |
| Utilisateurs, rôles, journal, sauvegardes (UC49-54) | ✓ | | | |

Un utilisateur de rôle **Oustaz** est lié à sa fiche Oustaz : il voit « Mes élèves » et ne peut
enregistrer ou valider la mémorisation que de ses propres élèves.

## Règles métier implémentées

- Identifiants générés automatiquement : `TLB2025001` (talibé), `ELV2025001` (élève), `OUS2025001` (Oustaz).
- Suppression logique (champ `actif`) des talibés, élèves et Oustaz ; historique conservé.
- Élève : naissance antérieure à l'inscription (contrainte en base), âge minimum 5 ans, contact tuteur
  obligatoire, niveau toujours affecté, mémorisation postérieure à l'inscription.
- Affectation : une seule affectation active par élève (index unique en base), clôture automatique de
  l'ancienne, date de début ≥ inscription, date de fin > date de début, Oustaz inactif refusé.
- Mémorisation : une seule par élève ; met à jour `coran_memorise` et `date_memorisation_coran`
  (équivalent du trigger `trg_update_coran_memorise`) ; récompense optionnelle liée.
- Suppressions : niveau protégé s'il a des élèves ; affectations, mémorisation et récompenses supprimées
  en cascade avec l'élève ; Oustaz protégé s'il a des affectations.
- Journal d'audit : connexions, échecs, créations, modifications (avec le détail des champs), exports,
  sauvegardes et restaurations.

## Sauvegardes (UC53, UC54)

Depuis *Administration → Sauvegardes* : lancer, télécharger ou restaurer une sauvegarde JSON.
Pour des sauvegardes automatiques, planifier la commande (exemple cron, tous les jours à 2 h) :

```
0 2 * * * cd /chemin/application_dahira && venv/bin/python manage.py sauvegarder_base --conserver 30
```

Pour une sauvegarde complète du serveur MySQL, utiliser en complément `mysqldump`.

## Tests

```bash
python manage.py test tests                     # sur MySQL (base test_dahira)
DB_ENGINE=sqlite python manage.py test tests    # sans serveur MySQL
```

## Mise en production (résumé)

`DJANGO_DEBUG=False`, une vraie `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS` renseigné,
`python manage.py collectstatic`, puis servir avec Gunicorn/uWSGI derrière Nginx (HTTPS).
