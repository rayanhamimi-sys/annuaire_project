import cProfile
import csv
import io
import pstats
from pathlib import Path
from time import perf_counter

from pydantic import ValidationError

from annuaire_project.modele import Etablissement

RACINE = Path(__file__).resolve().parents[1]
CHEMIN = RACINE / "donnees/brut/annuaire_complet.csv"


def lire_octets():
    return CHEMIN.read_bytes()


def decouper_csv():
    contenu = lire_octets().decode("utf-8-sig")
    return list(csv.reader(io.StringIO(contenu), delimiter=";"))


def nommer_colonnes():
    lignes = decouper_csv()
    colonnes = lignes[0]

    champs_utiles = [
        "identifiant_de_l_etablissement",
        "nom_etablissement",
        "type_etablissement",
        "statut_public_prive",
        "code_departement",
        "libelle_departement",
        "libelle_region",
        "etat",
    ]

    indices = [colonnes.index(champ) for champ in champs_utiles]

    return [
        {
            champ: ligne[indice]
            for champ, indice in zip(champs_utiles, indices, strict=True)
        }
        for ligne in lignes[1:]
    ]


def construire_champs():
    lignes = nommer_colonnes()

    return [
        {
            "identifiant": ligne["identifiant_de_l_etablissement"],
            "nom": ligne["nom_etablissement"],
            "type_etablissement": ligne["type_etablissement"] or None,
            "statut": ligne["statut_public_prive"] or None,
            "code_departement": ligne["code_departement"],
            "departement": ligne["libelle_departement"],
            "region": ligne["libelle_region"],
            "etat": ligne["etat"],
        }
        for ligne in lignes
    ]


def valider_pydantic():
    etablissements = []
    erreurs = 0

    for champs in construire_champs():
        try:
            etablissements.append(Etablissement.model_validate(champs))
        except ValidationError:
            erreurs += 1

    return etablissements, erreurs


def mesurer(fonction):
    durees = []

    for _ in range(3):
        debut = perf_counter()
        resultat = fonction()
        durees.append(perf_counter() - debut)
        del resultat

    return min(durees)


def main():
    etapes = [
        ("Lire les octets du disque", lire_octets),
        ("Decouper le CSV", decouper_csv),
        ("Nommer les colonnes", nommer_colonnes),
        ("Construire le dict de champs", construire_champs),
        ("Valider avec Pydantic", valider_pydantic),
    ]

    mesures = [mesurer(fonction) for _, fonction in etapes]

    total = mesures[-1]
    precedent = 0.0

    print("\n--- MESURES DU CHARGEMENT ---\n")

    print(f"{'Etape':35}{'Cumule':>12}{'Cout propre':>15}{'Part':>10}")

    for (nom, _), duree in zip(etapes, mesures, strict=True):
        cout = duree - precedent
        part = cout / total * 100

        print(f"{nom:35}{duree:>11.4f}s{cout:>14.4f}s{part:>9.2f}%")

        precedent = duree

    print(f"\nTemps total : {total:.4f} s")

    etablissements, erreurs = valider_pydantic()

    print(f"Etablissements valides : {len(etablissements)}")
    print(f"Etablissements rejetes : {erreurs}")

    profil = cProfile.Profile()
    profil.runcall(valider_pydantic)

    print("\n--- PROFIL CUMULATIVE ---\n")

    pstats.Stats(profil).strip_dirs().sort_stats("cumulative").print_stats(15)

    print("\n--- PROFIL TOTTIME ---\n")

    pstats.Stats(profil).strip_dirs().sort_stats("tottime").print_stats(15)


if __name__ == "__main__":
    main()
