"""Service HTTP d'extraction de factures, appelé par n8n.

POST /extraire  (multipart, champ « fichier » = un PDF)
  → {"statut": "OK" | "À vérifier" | "Erreur", "remarques": [...], "facture": {...}, ...}

L'extraction et les contrôles viennent du projet facture-extractor :
https://github.com/DrissAC/facture-extractor
"""

from __future__ import annotations

import os
import tempfile
from functools import lru_cache
from pathlib import Path

from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile

from facture_extractor.llm import ExtracteurLLM
from facture_extractor.pdf_reader import lire_pdf
from facture_extractor.validation import controler

try:
    from .registre import Registre
except ImportError:  # lancé directement depuis le dossier api/
    from registre import Registre

TAILLE_MAX = 15 * 1024 * 1024  # 15 Mo par facture

app = FastAPI(
    title="Extracteur de factures",
    description="Reçoit une facture PDF, en extrait les données avec un LLM et les vérifie.",
    version="1.0.0",
)


@lru_cache
def get_extracteur():
    return ExtracteurLLM().extraire


@lru_cache
def get_registre() -> Registre:
    return Registre(os.getenv("REGISTRE_CHEMIN", "/data/registre.sqlite"))


def verifier_cle(x_api_key: str | None = Header(default=None)) -> None:
    """Si API_CLE est définie, chaque appel doit fournir le même en-tête X-API-Key."""
    attendue = os.getenv("API_CLE")
    if attendue and x_api_key != attendue:
        raise HTTPException(status_code=401, detail="Clé d'API invalide")


@app.get("/sante")
def sante():
    return {"statut": "ok"}


@app.post("/extraire", dependencies=[Depends(verifier_cle)])
async def extraire(
    fichier: UploadFile = File(...),
    extraire_facture=Depends(get_extracteur),
    registre: Registre = Depends(get_registre),
):
    nom = Path(fichier.filename or "facture.pdf").name
    donnees = await fichier.read()
    if len(donnees) > TAILLE_MAX:
        raise HTTPException(status_code=413, detail="Fichier trop volumineux (15 Mo maximum)")
    if not donnees.startswith(b"%PDF"):
        raise HTTPException(status_code=415, detail="Le fichier n'est pas un PDF")

    reponse = {"fichier": nom, "statut": "OK", "remarques": [], "source": None, "facture": None}

    with tempfile.TemporaryDirectory() as dossier:
        chemin = Path(dossier) / "facture.pdf"
        chemin.write_bytes(donnees)
        try:
            contenu = lire_pdf(chemin)
            reponse["source"] = "image" if contenu.est_scanne else "texte"
            facture = extraire_facture(contenu)
        except Exception as e:  # on répond quand même, pour que n8n puisse alerter
            reponse["statut"] = "Erreur"
            reponse["remarques"] = [f"Extraction impossible : {e}"]
            return _avec_resume(reponse)

    remarques = controler(facture)
    original = registre.enregistrer(facture.fournisseur, facture.numero_facture, nom)
    if original:
        remarques.append(f"Doublon probable de {original}")

    reponse["facture"] = facture.model_dump()
    reponse["remarques"] = remarques
    reponse["statut"] = "À vérifier" if remarques else "OK"
    return _avec_resume(reponse)


def _avec_resume(reponse: dict) -> dict:
    """Ajoute les remarques en une seule ligne, plus simple à écrire dans une cellule."""
    reponse["remarques_texte"] = " · ".join(reponse["remarques"])
    return reponse
