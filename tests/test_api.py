"""Tests de l'API sans appel au LLM : l'extraction est simulée."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.app import app, get_extracteur, get_registre
from api.registre import Registre
from facture_extractor.schema import Facture

DEMO = Path(__file__).resolve().parent / "factures"


def facture(**kw):
    base = dict(fournisseur="Imprimerie du Canal SARL", siret="81245367900027", numero_facture="F2026-0412",
                date_facture="2026-10-03", date_echeance="2026-11-02",
                montant_ht=271.0, montant_tva=54.2, montant_ttc=325.2, taux_tva=20.0)
    return Facture(**(base | kw))


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.delenv("API_CLE", raising=False)
    registre = Registre(tmp_path / "registre.sqlite")
    reponses = {"valeur": facture()}
    app.dependency_overrides[get_extracteur] = lambda: (lambda contenu: reponses["valeur"])
    app.dependency_overrides[get_registre] = lambda: registre
    c = TestClient(app)
    c.reponses = reponses
    yield c
    app.dependency_overrides.clear()


def envoyer(client, nom="facture.pdf"):
    pdf = (DEMO / "facture_exemple.pdf").read_bytes()
    return client.post("/extraire", files={"fichier": (nom, pdf, "application/pdf")})


def test_sante(client):
    assert client.get("/sante").json() == {"statut": "ok"}


def test_facture_ok(client):
    r = envoyer(client).json()
    assert r["statut"] == "OK"
    assert r["facture"]["montant_ttc"] == 325.2
    assert r["source"] == "texte"
    assert r["remarques_texte"] == ""


def test_total_faux(client):
    client.reponses["valeur"] = facture(montant_ttc=335.2)
    r = envoyer(client).json()
    assert r["statut"] == "À vérifier"
    assert "HT + TVA ≠ TTC" in r["remarques_texte"]


def test_doublon_entre_deux_envois(client):
    assert envoyer(client, "a.pdf").json()["statut"] == "OK"
    r = envoyer(client, "copie.pdf").json()
    assert r["statut"] == "À vérifier"
    assert "Doublon probable de a.pdf" in r["remarques_texte"]


def test_refuse_un_non_pdf(client):
    r = client.post("/extraire", files={"fichier": ("x.txt", b"bonjour", "text/plain")})
    assert r.status_code == 415


def test_erreur_extraction(client):
    def boum(contenu):
        raise ValueError("réponse du modèle invalide")
    app.dependency_overrides[get_extracteur] = lambda: boum
    r = envoyer(client).json()
    assert r["statut"] == "Erreur"
    assert "réponse du modèle invalide" in r["remarques_texte"]


def test_cle_api(client, monkeypatch):
    monkeypatch.setenv("API_CLE", "secret")
    assert envoyer(client).status_code == 401
    pdf = (DEMO / "facture_exemple.pdf").read_bytes()
    r = client.post("/extraire", files={"fichier": ("f.pdf", pdf, "application/pdf")}, headers={"X-API-Key": "secret"})
    assert r.status_code == 200
