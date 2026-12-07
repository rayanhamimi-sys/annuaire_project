import pandas as pd
import pytest


@pytest.fixture
def tableau():
    def fabriquer(public=2, prive=1, sans_statut=1):
        return pd.DataFrame(
            {
                "statut_public_prive": (
                    ["Public"] * public + ["Privé"] * prive + [None] * sans_statut
                )
            }
        )

    return fabriquer


@pytest.fixture
def brut():
    def fabriquer(**ecrase):
        socle = {
            "identifiant_de_l_etablissement": "0010001A",
            "nom_etablissement": "Collège Alpha",
            "type_etablissement": "Collège",
            "statut_public_prive": "Public",
            "code_departement": "01",
            "libelle_departement": "Ain",
            "libelle_region": "Auvergne-Rhône-Alpes",
            "etat": "OUVERT",
        }

        inconnues = ecrase.keys() - socle.keys()
        if inconnues:
            raise ValueError(f"Champs inconnus : {inconnues}")

        socle.update(ecrase)
        return socle

    return fabriquer
