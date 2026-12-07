import csv
import os
from collections import defaultdict
from concurrent.futures import (
    ProcessPoolExecutor,
    ThreadPoolExecutor,
)
from math import asin, cos, radians, sin, sqrt
from time import perf_counter, sleep

from profiler_chargement import CHEMIN, construire_champs
from pydantic import ValidationError

from annuaire_project.modele import Etablissement

COEURS = os.cpu_count() or 4
OUVRIERS = min(8, COEURS)


# TRAVAIL A : attentes reseau simulees


def un_appel_reseau(_):
    sleep(0.12)
    return 100


# TRAVAIL B : calcul geographique


def charger_par_departement():
    par_dep = defaultdict(list)

    with CHEMIN.open(
        encoding="utf-8-sig",
        newline="",
    ) as fichier:
        lecteur = csv.DictReader(
            fichier,
            delimiter=";",
        )

        for ligne in lecteur:
            try:
                par_dep[ligne["code_departement"]].append(
                    (
                        float(ligne["latitude"]),
                        float(ligne["longitude"]),
                    )
                )
            except (TypeError, ValueError, KeyError):
                continue

    return [points for points in par_dep.values() if len(points) > 1]


def distance(a, b):
    lat1, lon1, lat2, lon2 = (
        radians(a[0]),
        radians(a[1]),
        radians(b[0]),
        radians(b[1]),
    )

    h = (
        sin((lat2 - lat1) / 2) ** 2
        + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    )

    return 2 * 6371 * asin(sqrt(min(1.0, h)))


def diametre(points):
    plus_grand = 0.0

    for i, a in enumerate(points):
        for b in points[i + 1 :]:
            d = distance(a, b)

            plus_grand = max(plus_grand, d)

    return round(plus_grand, 1)


# TRAVAIL C : validation Pydantic


def valider_paquet(paquet):
    valides = 0
    rejetes = 0

    for brut in paquet:
        try:
            Etablissement.model_validate(brut)
            valides += 1
        except ValidationError:
            rejetes += 1

    return valides, rejetes


# BANC DE MESURE COMMUN


def comparer(nom, fonction, taches):
    print(f"\n--- {nom} ---", flush=True)

    debut = perf_counter()
    sequentiel = list(map(fonction, taches))
    temps_seq = perf_counter() - debut

    print(
        f"Sequentiel : {temps_seq:.4f} s",
        flush=True,
    )

    debut = perf_counter()

    with ThreadPoolExecutor(OUVRIERS) as pool:
        fils = list(pool.map(fonction, taches))

    temps_fils = perf_counter() - debut

    print(
        f"Threads    : {temps_fils:.4f} s",
        flush=True,
    )

    debut = perf_counter()

    with ProcessPoolExecutor(OUVRIERS) as pool:
        processus = list(pool.map(fonction, taches))

    temps_proc = perf_counter() - debut

    print(
        f"Processus  : {temps_proc:.4f} s",
        flush=True,
    )

    assert sequentiel == fils == processus

    print("Resultats identiques : OK")
    print(f"Acceleration threads : {temps_seq / temps_fils:.2f}x")
    print(f"Acceleration processus : {temps_seq / temps_proc:.2f}x")

    return sequentiel


def main():
    print(f"Coeurs logiques : {COEURS}")
    print(f"Ouvriers utilises : {OUVRIERS}")

    # Travail A

    comparer(
        "A - 16 attentes reseau",
        un_appel_reseau,
        list(range(16)),
    )

    # Travail B

    lots = charger_par_departement()

    assert lots, "Aucune coordonnee geographique exploitable"

    paires = sum(len(p) * (len(p) - 1) // 2 for p in lots)

    print(f"\nDepartements : {len(lots)}")
    print(f"Paires a calculer : {paires:,}")

    comparer(
        "B - Diametre par departement",
        diametre,
        lots,
    )

    # Travail C

    donnees = construire_champs()

    taille = len(donnees) // OUVRIERS + 1

    paquets = [donnees[i : i + taille] for i in range(0, len(donnees), taille)]

    resultats = comparer(
        "C - Validation Pydantic",
        valider_paquet,
        paquets,
    )

    valides = sum(r[0] for r in resultats)
    rejetes = sum(r[1] for r in resultats)

    print(f"\nEtablissements valides : {valides}")
    print(f"Etablissements rejetes : {rejetes}")

    assert valides + rejetes == len(donnees)


if __name__ == "__main__":
    main()
