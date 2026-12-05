"""Registre des factures déjà reçues, pour repérer les doublons d'un envoi à l'autre.

Stocké dans un petit fichier SQLite (monté dans un volume Docker pour survivre aux redémarrages).
"""

from __future__ import annotations

import sqlite3
import threading
from datetime import datetime
from pathlib import Path


class Registre:
    def __init__(self, chemin: str | Path):
        self.chemin = Path(chemin)
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        self._verrou = threading.Lock()
        with self._connexion() as c:
            c.execute(
                """CREATE TABLE IF NOT EXISTS factures (
                       fournisseur TEXT NOT NULL,
                       numero TEXT NOT NULL,
                       fichier TEXT NOT NULL,
                       recue_le TEXT NOT NULL,
                       PRIMARY KEY (fournisseur, numero))"""
            )

    def _connexion(self) -> sqlite3.Connection:
        return sqlite3.connect(self.chemin)

    @staticmethod
    def _cle(fournisseur: str, numero: str) -> tuple[str, str]:
        return fournisseur.strip().lower(), numero.strip().lower()

    def enregistrer(self, fournisseur: str, numero: str, fichier: str) -> str | None:
        """Enregistre la facture. Si elle existe déjà, renvoie le nom du fichier d'origine."""
        cle = self._cle(fournisseur, numero)
        with self._verrou, self._connexion() as c:
            existante = c.execute(
                "SELECT fichier, recue_le FROM factures WHERE fournisseur = ? AND numero = ?", cle
            ).fetchone()
            if existante:
                return f"{existante[0]} (reçue le {existante[1][:10]})"
            c.execute(
                "INSERT INTO factures VALUES (?, ?, ?, ?)",
                (*cle, fichier, datetime.now().isoformat(timespec="seconds")),
            )
            return None
