
"""TP5 - Ingestion robuste de l'annuaire de l'Éducation nationale en CSV."""

import functools
import random
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import httpx
import pandas as pd


# ============================================================
# CONFIGURATION
# ============================================================

URL = (
    "https://data.education.gouv.fr/api/explore/v2.1"
    "/catalog/datasets/fr-en-annuaire-education/records"
)

DOSSIER = Path("donnees/brut")
TAILLE_PAGE = 100
PLAFOND = 10_000

TRI = (
    "identifiant_de_l_etablissement, "
    "nom_etablissement, adresse_1, code_postal"
)

CODES_REESSAYABLES = {429, 500, 502, 503, 504}

SEPARATEUR_CSV = ";"
ENCODAGE_CSV = "utf-8-sig"


# ============================================================
# ÉTAPE 1 - LIMITEUR DE DÉBIT
# ============================================================

class Debit:
    """Limite le nombre de requêtes par seconde."""

    def __init__(self, par_seconde=5):
        self.intervalle = 1.0 / par_seconde
        self.dernier = None

    def attendre(self):
        if self.dernier is not None:
            reste = self.intervalle - (
                time.monotonic() - self.dernier
            )

            if reste > 0:
                time.sleep(reste)

        self.dernier = time.monotonic()


debit = Debit(par_seconde=5)


# ============================================================
# ÉTAPE 2 - GESTION DE RETRY-AFTER
# ============================================================

def secondes_retry_after(entete):
    """Transforme Retry-After en secondes."""

    if entete is None:
        return None

    try:
        return max(0.0, float(entete))

    except ValueError:
        try:
            date = parsedate_to_datetime(entete)

            if date.tzinfo is None:
                date = date.replace(tzinfo=timezone.utc)

            return max(
                0.0,
                (
                    date - datetime.now(timezone.utc)
                ).total_seconds()
            )

        except (TypeError, ValueError, OverflowError):
            return None


# ============================================================
# ÉTAPE 3 - DÉCORATEUR DE RÉESSAI
# ============================================================

def reessayer(
    tentatives=5,
    attente_initiale=0.5,
    facteur=2,
    plafond=30
):
    """Relance les appels en cas d'erreur temporaire."""

    def decorateur(fonction):

        @functools.wraps(fonction)
        def enveloppe(*args, **kwargs):

            attente = attente_initiale
            derniere_exception = None

            for tentative in range(1, tentatives + 1):

                try:
                    return fonction(*args, **kwargs)

                except httpx.HTTPStatusError as erreur:

                    code = erreur.response.status_code

                    if code not in CODES_REESSAYABLES:
                        raise

                    derniere_exception = erreur

                    retry_after = secondes_retry_after(
                        erreur.response.headers.get("Retry-After")
                    )

                    description = f"HTTP {code}"

                except httpx.TransportError as erreur:

                    derniere_exception = erreur
                    retry_after = None
                    description = type(erreur).__name__

                if tentative == tentatives:
                    raise RuntimeError(
                        f"Échec après {tentatives} tentatives"
                    ) from derniere_exception

                pause = attente * random.uniform(0.5, 1.5)

                if retry_after is not None:
                    pause = max(pause, retry_after)

                print(
                    f"Erreur {description}, "
                    f"nouvel essai dans {pause:.1f} secondes"
                )

                time.sleep(pause)

                attente = min(
                    attente * facteur,
                    plafond
                )

        return enveloppe

    return decorateur


# ============================================================
# ÉTAPE 4 - INTERROGER L'API
# ============================================================

@reessayer()
def lire_page(client, params):
    """Envoie une requête à l'API."""

    debit.attendre()

    reponse = client.get(
        URL,
        params=params
    )

    reponse.raise_for_status()

    return reponse.json()


def obtenir_total(client):
    """Récupère le nombre total d'établissements."""

    donnees = lire_page(
        client,
        {"limit": 1}
    )

    return int(donnees["total_count"])


# ============================================================
# ÉTAPE 5 - RÉCUPÉRER TOUS LES DÉPARTEMENTS
# ============================================================

def obtenir_partitions(client):
    """Récupère les départements, page par page."""

    partitions = []
    offset = 0

    while True:

        donnees = lire_page(client, {
            "select": "code_departement, count(*) as n",
            "group_by": "code_departement",
            "order_by": "code_departement",
            "limit": 100,
            "offset": offset,
        })

        groupes = donnees["results"]

        print(
            f"Page à l'offset {offset} : "
            f"{len(groupes)} départements"
        )

        for groupe in groupes:

            code = groupe.get("code_departement")

            code = None if code is None else str(code)

            effectif = int(groupe["n"])

            partitions.append((code, effectif))

        if len(groupes) < 100:
            break

        offset += len(groupes)

    codes = [code for code, _ in partitions]

    if len(set(codes)) != len(codes):
        raise RuntimeError(
            "Un département apparaît plusieurs fois"
        )

    print(f"Total de départements : {len(partitions)}")

    return partitions


# ============================================================
# ÉTAPE 6 - RÉCUPÉRER LES ÉTABLISSEMENTS
# ============================================================

def condition_departement(code):
    """Construit le filtre pour un département."""

    if code is None:
        return "code_departement is null"

    return f'code_departement="{code}"'


def recuperer_departement(client, code, attendu):
    """Récupère les établissements d'un département."""

    if attendu > PLAFOND:
        raise RuntimeError(
            f"Le département {code} dépasse la limite de 10000"
        )

    lignes = []
    offset = 0

    while offset < attendu:

        limite = min(
            TAILLE_PAGE,
            attendu - offset
        )

        params = {
            "where": condition_departement(code),
            "order_by": TRI,
            "limit": limite,
            "offset": offset
        }

        donnees = lire_page(client, params)

        resultats = donnees["results"]

        if not resultats:
            raise RuntimeError(
                f"Page vide pour {code} à l'offset {offset}"
            )

        lignes.extend(resultats)

        offset += len(resultats)

    if len(lignes) != attendu:
        raise RuntimeError(
            f"Département {code} : "
            f"{len(lignes)} lignes obtenues "
            f"au lieu de {attendu}"
        )

    return lignes


# ============================================================
# ÉTAPE 7 - SAUVEGARDE ATOMIQUE EN CSV
# ============================================================

def nom_fichier(code):
    """Définit le nom du fichier CSV."""

    if code is None:
        code = "sans_code"

    return DOSSIER / f"dep={code}.csv"


def enregistrer_atomiquement(lignes, cible):
    """Enregistre les données en CSV de façon atomique."""

    provisoire = cible.with_suffix(".csv.partiel")

    tableau = pd.DataFrame(lignes)

    tableau.to_csv(
        provisoire,
        index=False,
        sep=SEPARATEUR_CSV,
        encoding=ENCODAGE_CSV
    )

    provisoire.replace(cible)


def lire_csv(fichier, colonnes=None):
    """Lit un fichier CSV en conservant les valeurs textuelles."""

    return pd.read_csv(
        fichier,
        sep=SEPARATEUR_CSV,
        encoding=ENCODAGE_CSV,
        dtype=str,
        keep_default_na=False,
        usecols=colonnes
    )


# ============================================================
# ÉTAPE 8 - ANALYSE DES DOUBLONS
# ============================================================

def analyser_doublons(tout):
    """Compare les lignes et les identifiants distincts."""

    identifiant = "identifiant_de_l_etablissement"

    if identifiant not in tout.columns:
        print("Colonne identifiant introuvable")
        return

    nb_uniques = tout[identifiant].nunique()

    doublons = tout[
        tout.duplicated(
            subset=[identifiant],
            keep=False
        )
    ]

    print("\n========== ANALYSE DES DOUBLONS ==========")

    print("Nombre de lignes :", len(tout))

    print(
        "Nombre d'identifiants distincts :",
        nb_uniques
    )

    print(
        "Nombre de lignes avec identifiant répété :",
        len(doublons)
    )

    if not doublons.empty:

        colonnes = [
            "identifiant_de_l_etablissement",
            "multi_uai",
            "code_departement",
            "nom_etablissement",
            "adresse_1"
        ]

        colonnes = [
            colonne
            for colonne in colonnes
            if colonne in doublons.columns
        ]

        print("\nExemples de doublons :")

        print(
            doublons[colonnes]
            .head(12)
            .to_string(index=False)
        )


# ============================================================
# ÉTAPE 9 - PROGRAMME PRINCIPAL
# ============================================================

def main():

    print("======================================")
    print("TP5 - INGESTION DES ÉTABLISSEMENTS")
    print("======================================")

    DOSSIER.mkdir(
        parents=True,
        exist_ok=True
    )

    with httpx.Client(timeout=30.0) as client:

        # Récupérer le total déclaré par l'API

        total = obtenir_total(client)

        print(f"\nTotal déclaré par l'API : {total}")

        # Récupérer les départements

        partitions = obtenir_partitions(client)

        total_partitions = sum(
            effectif
            for _, effectif in partitions
        )

        print(
            f"Nombre de partitions : {len(partitions)}"
        )

        print(
            f"Somme des partitions : {total_partitions}"
        )

        if total_partitions != total:
            raise RuntimeError(
                "ERREUR : la somme des départements "
                "est différente du total de l'API"
            )

        print("\nVérification des partitions : OK")

        # Télécharger chaque département

        for numero, (code, effectif) in enumerate(
            partitions,
            start=1
        ):

            cible = nom_fichier(code)

            # Reprise sans retélécharger

            if cible.exists():

                fichier = lire_csv(
                    cible,
                    ["identifiant_de_l_etablissement"]
                )

                if len(fichier) != effectif:
                    raise RuntimeError(
                        f"Fichier {cible} incomplet : "
                        f"{len(fichier)} lignes "
                        f"au lieu de {effectif}"
                    )

                print(
                    f"[{numero}/{len(partitions)}] "
                    f"{code} : déjà téléchargé"
                )

                continue

            # Télécharger les données

            lignes = recuperer_departement(
                client,
                code,
                effectif
            )

            # Sauvegarder en CSV

            enregistrer_atomiquement(
                lignes,
                cible
            )

            print(
                f"[{numero}/{len(partitions)}] "
                f"{code} : {len(lignes)} établissements"
            )

    # ========================================================
    # ÉTAPE 10 - VÉRIFICATION FINALE
    # ========================================================

    fichiers = sorted(
        DOSSIER.glob("dep=*.csv")
    )

    if len(fichiers) != len(partitions):
        raise RuntimeError(
            "Le nombre de fichiers ne correspond pas "
            "au nombre de départements"
        )

    tout = pd.concat(
        [
            lire_csv(fichier)
            for fichier in fichiers
        ],
        ignore_index=True
    )

    print("\n======================================")
    print("RÉSULTATS FINAUX")
    print("======================================")

    print(f"Total récupéré : {len(tout)}")
    print(f"Total attendu : {total}")

    if len(tout) != total:
        raise RuntimeError(
            f"TOTAL INCORRECT : {len(tout)} != {total}"
        )

    # ========================================================
    # ÉTAPE 11 - EXPORT GLOBAL EN CSV
    # ========================================================

    export_global = DOSSIER / "annuaire_complet.csv"

    export_partiel = DOSSIER / "annuaire_complet.csv.partiel"

    tout.to_csv(
        export_partiel,
        index=False,
        sep=SEPARATEUR_CSV,
        encoding=ENCODAGE_CSV
    )

    export_partiel.replace(export_global)

    print(f"\nCSV global enregistré : {export_global}")

    print(
        "\nSUCCÈS : tous les établissements "
        "ont été récupérés !"
    )

    # Analyse des doublons

    analyser_doublons(tout)


# ============================================================
# LANCEMENT DU PROGRAMME
# ============================================================

if __name__ == "__main__":
    main()
