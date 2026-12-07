
import pytest
from pydantic import ValidationError

from annuaire_project.modele import Etablissement


def construire_etablissement(donnees):
    return Etablissement(
        identifiant=donnees["identifiant_de_l_etablissement"],
        nom=donnees["nom_etablissement"],
        type_etablissement=donnees["type_etablissement"],
        statut=donnees["statut_public_prive"],
        code_departement=donnees["code_departement"],
        departement=donnees["libelle_departement"],
        region=donnees["libelle_region"],
        etat=donnees["etat"],
    )


@pytest.mark.parametrize(
    "code, attendu",
    [
        ("1", "001"),
        ("01", "001"),
        ("001", "001"),
        ("75", "075"),
        ("2A", "02A"),
        ("2B", "02B"),
        ("971", "971"),
        ("976", "976"),
    ],
)
def test_code_departement(brut, code, attendu):
    donnees = brut(code_departement=code)
    etablissement = construire_etablissement(donnees)

    assert etablissement.code_departement == attendu


def test_statut_absent(brut):
    # Un statut inconnu doit être accepté pour ne pas
    # exclure un établissement des données.
    donnees = brut(statut_public_prive=None)
    etablissement = construire_etablissement(donnees)

    assert etablissement.statut is None


def test_type_etablissement_absent(brut):
    # Le type est indispensable pour catégoriser
    # correctement un établissement.
    donnees = brut(type_etablissement=None)

    with pytest.raises(ValidationError):
        construire_etablissement(donnees)
