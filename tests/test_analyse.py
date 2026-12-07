
import pytest

from annuaire_project.analyse import calculer_repartition_public_prive


def test_repartition_public_prive_sans_statut(tableau):
    df = tableau(public=2, prive=1, sans_statut=1)

    public, prive, pourcentage = calculer_repartition_public_prive(df)

    assert pourcentage == pytest.approx(66.6667, abs=0.001)
