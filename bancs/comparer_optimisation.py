import gc
from time import perf_counter

import profiler_chargement as profil


def nommer_colonnes_original():
    lignes = profil.decouper_csv()
    colonnes = lignes[0]

    return [dict(zip(colonnes, ligne, strict=False)) for ligne in lignes[1:]]


nommer_colonnes_optimise = profil.nommer_colonnes


def mesurer(fonction):
    profil.nommer_colonnes = fonction

    gc.collect()

    debut = perf_counter()
    etablissements, erreurs = profil.valider_pydantic()
    duree = perf_counter() - debut

    return duree, etablissements, erreurs


def main():
    avant = []
    apres = []

    for passage in range(3):
        print(f"\nPassage {passage + 1}")

        versions = [
            ("Avant", nommer_colonnes_original),
            ("Apres", nommer_colonnes_optimise),
        ]

        if passage % 2:
            versions.reverse()

        resultats = {}

        for nom, fonction in versions:
            duree, etablissements, erreurs = mesurer(fonction)

            resultats[nom] = (etablissements, erreurs)

            if nom == "Avant":
                avant.append(duree)
            else:
                apres.append(duree)

            print(f"{nom} : {duree:.4f} s")

        assert resultats["Avant"] == resultats["Apres"]

        print("Resultats identiques : OK")

        del resultats, etablissements

    temps_avant = min(avant)
    temps_apres = min(apres)

    gain = (1 - temps_apres / temps_avant) * 100

    print("\n--- COMPARAISON FINALE ---")
    print(f"Avant : {temps_avant:.4f} s")
    print(f"Apres : {temps_apres:.4f} s")
    print(f"Gain : {gain:.2f} %")
    print(f"Acceleration : {temps_avant / temps_apres:.2f}x")


if __name__ == "__main__":
    main()
