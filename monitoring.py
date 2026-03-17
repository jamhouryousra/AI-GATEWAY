# monitoring.py - Monitoring des appels API
# ==========================================
# Projet 13 : Extracteur de Données de Formulaires
# Tracks: latency, token usage, cost, error rate per model

from __future__ import annotations

import logging
import sqlite3
from datetime import datetime

from config import DB_PATH

logger = logging.getLogger(__name__)

# ── Approximate cost per 1M tokens (USD) — OpenRouter pricing ──
MODEL_COSTS: dict[str, dict[str, float]] = {
    "mistralai/mistral-large":       {"input": 3.00, "output": 9.00},
    "mistralai/mistral-medium-3":    {"input": 0.40, "output": 2.00},
    "openai/gpt-4o-mini":            {"input": 0.15, "output": 0.60},
    "google/gemini-2.0-flash-001":   {"input": 0.10, "output": 0.40},
}
DEFAULT_COST = {"input": 1.00, "output": 3.00}


# ──────────────────────────────────────────────────────────
# INIT
# ──────────────────────────────────────────────────────────

def init_monitoring_db() -> None:
    """Create the api_calls monitoring table if it does not exist."""
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS api_calls (
                id                 INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp          TEXT    NOT NULL,
                model              TEXT    NOT NULL,
                latency_ms         REAL    NOT NULL DEFAULT 0,
                tokens_input       INTEGER NOT NULL DEFAULT 0,
                tokens_output      INTEGER NOT NULL DEFAULT 0,
                estimated_cost_usd REAL    NOT NULL DEFAULT 0,
                status             TEXT    NOT NULL DEFAULT 'success',
                extraction_id      TEXT,
                error_message      TEXT,
                created_at         TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_calls_model  ON api_calls(model)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_calls_status ON api_calls(status)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_calls_ts     ON api_calls(created_at)")
        conn.commit()
        logger.info("Monitoring DB initialisé.")
    except sqlite3.Error as e:
        logger.error("Erreur init monitoring DB : %s", e)
        raise
    finally:
        conn.close()


# ──────────────────────────────────────────────────────────
# HELPERS
# ──────────────────────────────────────────────────────────

def estimate_cost(model: str, tokens_input: int, tokens_output: int) -> float:
    """Return estimated USD cost for a call based on token counts."""
    rates = MODEL_COSTS.get(model, DEFAULT_COST)
    return (tokens_input * rates["input"] + tokens_output * rates["output"]) / 1_000_000


# ──────────────────────────────────────────────────────────
# WRITE
# ──────────────────────────────────────────────────────────

def log_api_call(
    model: str,
    latency_ms: float,
    tokens_input: int = 0,
    tokens_output: int = 0,
    status: str = "success",
    extraction_id: str | None = None,
    error_message: str | None = None,
) -> None:
    """Persist one API call record to the monitoring table."""
    cost = estimate_cost(model, tokens_input, tokens_output)
    now = datetime.now().isoformat()
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute(
            """
            INSERT INTO api_calls
                (timestamp, model, latency_ms, tokens_input, tokens_output,
                 estimated_cost_usd, status, extraction_id, error_message, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (now, model, round(latency_ms, 2), tokens_input, tokens_output,
             cost, status, extraction_id, error_message, now),
        )
        conn.commit()
        logger.info("API call logged — model=%s latency=%.0fms status=%s", model, latency_ms, status)
    except sqlite3.Error as e:
        logger.error("Erreur log_api_call : %s", e)
    finally:
        conn.close()


# ──────────────────────────────────────────────────────────
# READ
# ──────────────────────────────────────────────────────────

def get_monitoring_stats() -> dict:
    """
    Return aggregated monitoring statistics.

    {
        total, success, error,
        total_cost_usd, total_tokens_in, total_tokens_out,
        avg_latency_ms,
        per_model: [{ model, calls, avg_latency, min_latency, max_latency,
                      total_tokens_in, total_tokens_out, total_cost, errors, error_rate }]
    }
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        cur = conn.cursor()

        cur.execute("SELECT COUNT(*) FROM api_calls")
        total = cur.fetchone()[0]

        cur.execute("SELECT status, COUNT(*) FROM api_calls GROUP BY status")
        status_map = {r[0]: r[1] for r in cur.fetchall()}

        cur.execute("SELECT AVG(latency_ms) FROM api_calls WHERE status='success'")
        avg_lat = cur.fetchone()[0] or 0.0

        cur.execute("SELECT SUM(estimated_cost_usd) FROM api_calls")
        total_cost = cur.fetchone()[0] or 0.0

        cur.execute("SELECT SUM(tokens_input), SUM(tokens_output) FROM api_calls")
        row = cur.fetchone()
        total_tokens_in  = row[0] or 0
        total_tokens_out = row[1] or 0

        cur.execute("""
            SELECT
                model,
                COUNT(*) AS calls,
                AVG(latency_ms) AS avg_latency,
                MIN(latency_ms) AS min_latency,
                MAX(latency_ms) AS max_latency,
                SUM(tokens_input)  AS total_tokens_in,
                SUM(tokens_output) AS total_tokens_out,
                SUM(estimated_cost_usd) AS total_cost,
                SUM(CASE WHEN status='error' THEN 1 ELSE 0 END) AS errors
            FROM api_calls
            GROUP BY model
            ORDER BY calls DESC
        """)
        per_model = []
        for r in cur.fetchall():
            d = dict(r)
            d["error_rate"] = (d["errors"] / d["calls"] * 100) if d["calls"] else 0.0
            per_model.append(d)

        return {
            "total":            total,
            "success":          status_map.get("success", 0),
            "error":            status_map.get("error",   0),
            "avg_latency_ms":   round(avg_lat, 1),
            "total_cost_usd":   round(total_cost, 6),
            "total_tokens_in":  total_tokens_in,
            "total_tokens_out": total_tokens_out,
            "per_model":        per_model,
        }
    except sqlite3.Error as e:
        logger.error("Erreur get_monitoring_stats : %s", e)
        return {
            "total": 0, "success": 0, "error": 0, "avg_latency_ms": 0.0,
            "total_cost_usd": 0.0, "total_tokens_in": 0, "total_tokens_out": 0,
            "per_model": [],
        }
    finally:
        conn.close()


def get_recent_calls(limit: int = 50) -> list[dict]:
    """Return the most recent API call records."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT id, timestamp, model, latency_ms, tokens_input, tokens_output,
                   estimated_cost_usd, status, extraction_id, error_message
            FROM api_calls
            ORDER BY created_at DESC
            LIMIT ?
        """, (limit,))
        return [dict(r) for r in cur.fetchall()]
    except sqlite3.Error as e:
        logger.error("Erreur get_recent_calls : %s", e)
        return []
    finally:
        conn.close()


def clear_monitoring_data() -> None:
    """Delete all monitoring records (for reset/testing)."""
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute("DELETE FROM api_calls")
        conn.commit()
        logger.info("Monitoring data cleared.")
    finally:
        conn.close()