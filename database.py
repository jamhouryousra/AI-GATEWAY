# database.py - Gestion de la base de données SQLite
# =====================================================
# Projet 13 : Extracteur de Données de Formulaires
#
# Ce module gère :
#   1. La création et initialisation des tables
#   2. La sauvegarde des résultats d'extraction
#   3. La récupération des extractions (liste, par ID)
#   4. Les statistiques de la base

from __future__ import annotations

import json
import logging
import sqlite3
from datetime import datetime

from config import DB_PATH

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────
# CONNEXION ET INITIALISATION
# ──────────────────────────────────────────────────────────

def get_connection() -> sqlite3.Connection:
    """
    Retourne une connexion SQLite configurée.
    row_factory = sqlite3.Row permet l'accès aux colonnes par nom.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    # Activer les foreign keys et WAL pour de meilleures performances
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db() -> None:
    """
    Initialise la base de données SQLite.

    Crée la table `formulaires` et ses index si inexistants.
    Peut être appelée plusieurs fois sans risque (CREATE IF NOT EXISTS).

    Table `formulaires` :
        id             : PK auto-incrémentée
        extraction_id  : Identifiant unique de l'extraction (ex: form_20260302_143052)
        timestamp      : Horodatage de l'extraction (ISO 8601)
        source_file    : Nom du fichier source uploadé
        data_json      : JSON complet (données + confiance + validation)
        status         : 'valid' | 'incomplete' | 'invalid'
        needs_review   : 1 si révision humaine requise, 0 sinon
        created_at     : Horodatage d'insertion en base
    """
    conn = get_connection()
    try:
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS formulaires (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                extraction_id TEXT    UNIQUE NOT NULL,
                timestamp     TEXT    NOT NULL,
                source_file   TEXT,
                data_json     TEXT    NOT NULL,
                status        TEXT    NOT NULL
                              CHECK(status IN ('valid', 'incomplete', 'invalid')),
                needs_review  INTEGER NOT NULL DEFAULT 0,
                created_at    TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Index pour accélérer les filtres fréquents
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_status ON formulaires(status)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_needs_review ON formulaires(needs_review)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_created_at ON formulaires(created_at)"
        )

        conn.commit()
        logger.info("Base de données initialisée : %s", DB_PATH)

    except sqlite3.Error as e:
        logger.error("Erreur lors de l'initialisation de la base de données : %s", e)
        raise
    finally:
        conn.close()


# ──────────────────────────────────────────────────────────
# OPÉRATIONS CRUD
# ──────────────────────────────────────────────────────────

def save_extraction(
    extraction_id: str,
    source_file: str,
    extraction_result: dict,
    validation_result: dict,
) -> bool:
    """
    Sauvegarde un résultat d'extraction complet dans la base de données.

    Le champ `data_json` stocke un objet JSON contenant :
        - extraction_id
        - data (valeurs extraites)
        - confidence (scores par champ)
        - validation (statut, erreurs, warnings)

    Args:
        extraction_id     : Identifiant unique (ex: "form_20260302_143052")
        source_file       : Nom du fichier source
        extraction_result : {"extracted_data": {...}, "confidence": {...}}
        validation_result : {"status": ..., "errors": [...], "warnings": [...], ...}

    Returns:
        True  : Sauvegarde réussie
        False : Extraction déjà existante (extraction_id dupliqué)

    Raises:
        sqlite3.Error : En cas d'erreur inattendue de la base
    """
    # Construire le JSON complet à persister
    data_to_store = {
        "extraction_id": extraction_id,
        "data": extraction_result.get("extracted_data", {}),
        "confidence": extraction_result.get("confidence", {}),
        "validation": validation_result,
    }

    now = datetime.now().isoformat()
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO formulaires
                (extraction_id, timestamp, source_file, data_json,
                 status, needs_review, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                extraction_id,
                now,
                source_file,
                json.dumps(data_to_store, ensure_ascii=False),
                validation_result["status"],
                1 if validation_result.get("needs_review") else 0,
                now,
            ),
        )
        conn.commit()
        logger.info("Extraction sauvegardée : %s (status=%s)", extraction_id, validation_result["status"])
        return True

    except sqlite3.IntegrityError:
        # UNIQUE constraint sur extraction_id
        logger.warning("Extraction déjà présente en base : %s", extraction_id)
        return False

    except sqlite3.Error as e:
        logger.error("Erreur lors de la sauvegarde de %s : %s", extraction_id, e)
        raise

    finally:
        conn.close()


def get_all_extractions() -> list:
    """
    Récupère toutes les extractions, triées par date décroissante.

    Returns:
        Liste de dicts, chaque dict représente une ligne de la table.
        La colonne `data_json` est automatiquement dé-sérialisée en dict Python.
    """
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, extraction_id, timestamp, source_file, data_json,
                   status, needs_review, created_at
            FROM formulaires
            ORDER BY created_at DESC
        """)
        rows = cursor.fetchall()
        result = []
        for row in rows:
            entry = dict(row)
            try:
                entry["data_json"] = json.loads(entry["data_json"])
            except (json.JSONDecodeError, TypeError):
                logger.warning("JSON invalide pour extraction %s", entry["extraction_id"])
            result.append(entry)
        return result

    except sqlite3.Error as e:
        logger.error("Erreur lors de la récupération des extractions : %s", e)
        raise
    finally:
        conn.close()


def get_extraction_by_id(extraction_id: str) -> dict | None:
    """
    Récupère une extraction spécifique par son identifiant.

    Args:
        extraction_id: Identifiant de l'extraction

    Returns:
        dict de la ligne, ou None si non trouvée.
    """
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, extraction_id, timestamp, source_file, data_json,
                   status, needs_review, created_at
            FROM formulaires
            WHERE extraction_id = ?
            """,
            (extraction_id,),
        )
        row = cursor.fetchone()
        if row is None:
            return None
        entry = dict(row)
        try:
            entry["data_json"] = json.loads(entry["data_json"])
        except (json.JSONDecodeError, TypeError):
            pass
        return entry

    except sqlite3.Error as e:
        logger.error("Erreur lors de la récupération de %s : %s", extraction_id, e)
        raise
    finally:
        conn.close()


def delete_extraction(extraction_id: str) -> bool:
    """
    Supprime une extraction de la base de données.

    Returns:
        True  : Ligne supprimée
        False : Extraction non trouvée
    """
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM formulaires WHERE extraction_id = ?",
            (extraction_id,),
        )
        conn.commit()
        deleted = cursor.rowcount > 0
        if deleted:
            logger.info("Extraction supprimée : %s", extraction_id)
        else:
            logger.warning("Extraction introuvable pour suppression : %s", extraction_id)
        return deleted

    except sqlite3.Error as e:
        logger.error("Erreur lors de la suppression de %s : %s", extraction_id, e)
        raise
    finally:
        conn.close()


# ──────────────────────────────────────────────────────────
# STATISTIQUES
# ──────────────────────────────────────────────────────────

def get_stats() -> dict:
    """
    Retourne les statistiques globales de la base de données.

    Returns:
        {
            "total":        int  — Nombre total d'extractions,
            "valid":        int  — Nombre de statut 'valid',
            "incomplete":   int  — Nombre de statut 'incomplete',
            "invalid":      int  — Nombre de statut 'invalid',
            "needs_review": int  — Nombre marqués pour révision
        }
    """
    conn = get_connection()
    try:
        cursor = conn.cursor()
        stats = {}

        cursor.execute("SELECT COUNT(*) FROM formulaires")
        stats["total"] = cursor.fetchone()[0]

        for status in ("valid", "incomplete", "invalid"):
            cursor.execute(
                "SELECT COUNT(*) FROM formulaires WHERE status = ?", (status,)
            )
            stats[status] = cursor.fetchone()[0]

        cursor.execute(
            "SELECT COUNT(*) FROM formulaires WHERE needs_review = 1"
        )
        stats["needs_review"] = cursor.fetchone()[0]

        return stats

    except sqlite3.Error as e:
        logger.error("Erreur lors du calcul des statistiques : %s", e)
        return {"total": 0, "valid": 0, "incomplete": 0, "invalid": 0, "needs_review": 0}
    finally:
        conn.close()
