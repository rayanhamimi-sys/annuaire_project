
import pytest
import requests

from annuaire_project.lecture import LecteurApi


class FausseReponse:
    def __init__(self, resultats, status_code=200):
        self.resultats = resultats
        self.status_code = status_code

    def json(self):
        return {"results": self.resultats}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(
                f"HTTP {self.status_code}"
            )


@pytest.fixture
def lecteur(monkeypatch):
    monkeypatch.setattr(
        LecteurApi,
        "URL",
        "https://api.invalide",
    )
    return LecteurApi()


def test_page_rendue_telle_quelle(
    monkeypatch, lecteur, brut
):
    page = [brut(), brut(nom_etablissement="Collège Beta")]

    def faux_get(url, **kwargs):
        offset = int(kwargs["params"]["offset"])
        return FausseReponse(page if offset == 0 else [])

    monkeypatch.setattr(requests, "get", faux_get)

    assert list(lecteur.lire()) == page


def test_timeout_toujours_present(
    monkeypatch, lecteur
):
    appels = []

    def faux_get(url, **kwargs):
        appels.append(kwargs)
        return FausseReponse([])

    monkeypatch.setattr(requests, "get", faux_get)

    list(lecteur.lire())

    assert appels
    assert all(
        appel.get("timeout") == 30
        for appel in appels
    )


def test_erreur_http_500(monkeypatch, lecteur):
    def faux_get(url, **kwargs):
        return FausseReponse([], status_code=500)

    monkeypatch.setattr(requests, "get", faux_get)

    with pytest.raises(requests.HTTPError):
        list(lecteur.lire())


def test_pagination_et_arret(
    monkeypatch, lecteur, brut
):
    offsets = []

    pages = {
        0: [brut()] * 100,
        100: [brut()] * 100,
        200: [brut()] * 20,
    }

    def faux_get(url, **kwargs):
        offset = int(kwargs["params"]["offset"])
        offsets.append(offset)
        return FausseReponse(pages.get(offset, []))

    monkeypatch.setattr(requests, "get", faux_get)

    resultats = list(lecteur.lire())

    assert len(resultats) == 220
    assert offsets == [0, 100, 200]
