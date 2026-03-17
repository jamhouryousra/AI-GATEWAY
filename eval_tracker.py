# eval_tracker.py - Suivi de l'évolution des scores DeepEval dans le temps
# =========================================================================
# Projet 13 : FormAI Extractor — Master IA
#
# Ce module permet de :
#   1. Sauvegarder chaque résultat d'évaluation en base SQLite
#   2. Calculer les tendances (amélioration / régression / stable)
#   3. Comparer le dernier run à la moyenne historique
#   4. Générer des alertes si un score chute sous un seuil
#   5. Retourner les données pour les courbes temporelles

from __future__ import annotations

import json
import logging
import sqlite3
from datetime import datetime
from typing import Literal

from config import DB_PATH
from deepeval_module import EvalReport

logger = logging.getLogger(__name__)

# ── Seuils d'alerte (configurable) ──
ALERT_THRESHOLDS = {
    "Faithfulness":            0.70,
    "Schema Compliance":       0.85,
    "Format Validity":         0.80,
    "Confidence Calibration":  0.60,
    "GEval (LLM-as-judge)":    0.60,
    "overall":                 0.70,
}

TrendType = Literal["amélioration", "régression", "stable", "premier run"]


# ──────────────────────────────────────────────────────────
# INIT
# ──────────────────────────────────────────────────────────

def init_eval_tracker_db() -> None:
    """Crée la table eval_runs si elle n'existe pas."""
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS eval_runs (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id         TEXT    NOT NULL UNIQUE,
                timestamp      TEXT    NOT NULL,
                model          TEXT    NOT NULL,
                source_file    TEXT,
                overall_score  REAL    NOT NULL,
                grade          TEXT    NOT NULL,
                fields_found   INTEGER NOT NULL DEFAULT 0,
                fields_total   INTEGER NOT NULL DEFAULT 0,
                metrics_json   TEXT    NOT NULL,
                created_at     TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_eval_model ON eval_runs(model)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_eval_ts    ON eval_runs(timestamp)")
        conn.commit()
        logger.info("eval_tracker DB initialisé.")
    except sqlite3.Error as e:
        logger.error("Erreur init eval_tracker DB : %s", e)
        raise
    finally:
        conn.close()


# ──────────────────────────────────────────────────────────
# SAVE
# ──────────────────────────────────────────────────────────

def save_eval_run(report: EvalReport, source_file: str = "") -> str:
    """
    Persiste un EvalReport en base.
    Retourne le run_id généré.
    """
    run_id = f"eval_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}"
    now    = datetime.now().isoformat()

    metrics_data = [
        {
            "name":    m.name,
            "score":   m.score,
            "passed":  m.passed,
            "reason":  m.reason,
        }
        for m in report.metrics
    ]

    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute("""
            INSERT INTO eval_runs
                (run_id, timestamp, model, source_file, overall_score, grade,
                 fields_found, fields_total, metrics_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            run_id, now, report.model, source_file,
            report.overall_score, report.grade,
            report.fields_found, report.fields_total,
            json.dumps(metrics_data, ensure_ascii=False), now,
        ))
        conn.commit()
        logger.info("Eval run sauvegardé : %s (modèle=%s score=%.0f%%)", run_id, report.model, report.overall_score * 100)
    except sqlite3.Error as e:
        logger.error("Erreur save_eval_run : %s", e)
    finally:
        conn.close()

    return run_id


# ──────────────────────────────────────────────────────────
# READ
# ──────────────────────────────────────────────────────────

def get_eval_history(model: str | None = None, limit: int = 100) -> list[dict]:
    """
    Retourne l'historique des runs d'évaluation, optionnellement filtré par modèle.
    Chaque dict contient : run_id, timestamp, model, overall_score, grade, metrics_json (parsé).
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        if model:
            rows = conn.execute("""
                SELECT * FROM eval_runs WHERE model = ?
                ORDER BY timestamp DESC LIMIT ?
            """, (model, limit)).fetchall()
        else:
            rows = conn.execute("""
                SELECT * FROM eval_runs
                ORDER BY timestamp DESC LIMIT ?
            """, (limit,)).fetchall()

        result = []
        for r in rows:
            d = dict(r)
            try:
                d["metrics"] = json.loads(d["metrics_json"])
            except Exception:
                d["metrics"] = []
            result.append(d)
        return result
    except sqlite3.Error as e:
        logger.error("Erreur get_eval_history : %s", e)
        return []
    finally:
        conn.close()


def get_models_with_history() -> list[str]:
    """Retourne la liste des modèles ayant au moins un run sauvegardé."""
    conn = sqlite3.connect(DB_PATH)
    try:
        rows = conn.execute("SELECT DISTINCT model FROM eval_runs ORDER BY model").fetchall()
        return [r[0] for r in rows]
    except sqlite3.Error:
        return []
    finally:
        conn.close()


# ──────────────────────────────────────────────────────────
# TREND ANALYSIS
# ──────────────────────────────────────────────────────────

def compute_trend(scores: list[float], window: int = 3) -> TrendType:
    """
    Détermine la tendance d'une série de scores (du plus récent au plus ancien).

    Règles :
      - < 2 points  → "premier run"
      - delta > +3% → "amélioration"
      - delta < -3% → "régression"
      - sinon       → "stable"
    """
    if len(scores) < 2:
        return "premier run"

    recent   = sum(scores[:min(window, len(scores))]) / min(window, len(scores))
    previous = sum(scores[min(window, len(scores)):min(window * 2, len(scores))]) / max(1, len(scores[min(window, len(scores)):min(window * 2, len(scores))]))

    delta = recent - previous
    if delta > 0.03:  return "amélioration"
    if delta < -0.03: return "régression"
    return "stable"


def trend_icon(trend: TrendType) -> str:
    return {
        "amélioration": "📈",
        "régression":   "📉",
        "stable":       "➡️",
        "premier run":  "🆕",
    }.get(trend, "❓")


def trend_color(trend: TrendType) -> str:
    return {
        "amélioration": "#10b981",
        "régression":   "#ef4444",
        "stable":       "#f59e0b",
        "premier run":  "#06b6d4",
    }.get(trend, "#64748b")


# ──────────────────────────────────────────────────────────
# ALERTS
# ──────────────────────────────────────────────────────────

def check_alerts(report: EvalReport) -> list[dict]:
    """
    Vérifie si des scores sont sous le seuil d'alerte.

    Retourne une liste d'alertes :
    [{ "metric": str, "score": float, "threshold": float, "severity": "warning"|"critical" }]
    """
    alerts = []

    # Overall score
    threshold = ALERT_THRESHOLDS.get("overall", 0.70)
    if report.overall_score < threshold:
        severity = "critical" if report.overall_score < threshold * 0.8 else "warning"
        alerts.append({
            "metric":    "Score global",
            "score":     report.overall_score,
            "threshold": threshold,
            "severity":  severity,
            "message":   f"Score global {report.overall_score:.0%} sous le seuil de {threshold:.0%}",
        })

    # Per-metric
    for metric in report.metrics:
        threshold = ALERT_THRESHOLDS.get(metric.name, 0.60)
        if metric.score < threshold:
            severity = "critical" if metric.score < threshold * 0.75 else "warning"
            alerts.append({
                "metric":    metric.name,
                "score":     metric.score,
                "threshold": threshold,
                "severity":  severity,
                "message":   f"{metric.name} : {metric.score:.0%} < seuil {threshold:.0%}",
            })

    return alerts


# ──────────────────────────────────────────────────────────
# COMPARISON: last run vs historical average
# ──────────────────────────────────────────────────────────

def compare_to_baseline(report: EvalReport) -> dict:
    """
    Compare le rapport actuel à la moyenne historique pour ce modèle.

    Retourne :
    {
        "has_history": bool,
        "n_previous_runs": int,
        "historical_avg": float,
        "delta": float,             # positif = amélioration
        "trend": TrendType,
        "per_metric": {
            metric_name: { "current": float, "historical_avg": float, "delta": float, "trend": TrendType }
        }
    }
    """
    history = get_eval_history(model=report.model, limit=50)

    if not history:
        return {
            "has_history":    False,
            "n_previous_runs": 0,
            "historical_avg": 0.0,
            "delta":          0.0,
            "trend":          "premier run",
            "per_metric":     {},
        }

    # Overall trend
    all_overall = [h["overall_score"] for h in history]
    hist_avg    = sum(all_overall) / len(all_overall)
    delta       = report.overall_score - hist_avg
    scores_with_current = [report.overall_score] + all_overall
    trend       = compute_trend(scores_with_current)

    # Per-metric
    per_metric = {}
    for metric in report.metrics:
        metric_scores = []
        for h in history:
            for m in h.get("metrics", []):
                if m["name"] == metric.name:
                    metric_scores.append(m["score"])
                    break

        if metric_scores:
            m_avg   = sum(metric_scores) / len(metric_scores)
            m_delta = metric.score - m_avg
            m_trend = compute_trend([metric.score] + metric_scores)
        else:
            m_avg   = 0.0
            m_delta = 0.0
            m_trend = "premier run"

        per_metric[metric.name] = {
            "current":        metric.score,
            "historical_avg": round(m_avg, 3),
            "delta":          round(m_delta, 3),
            "trend":          m_trend,
        }

    return {
        "has_history":     True,
        "n_previous_runs": len(history),
        "historical_avg":  round(hist_avg, 3),
        "delta":           round(delta, 3),
        "trend":           trend,
        "per_metric":      per_metric,
    }


# ──────────────────────────────────────────────────────────
# TIME SERIES DATA (pour les charts)
# ──────────────────────────────────────────────────────────

def get_time_series(model: str | None = None) -> dict:
    """
    Retourne les séries temporelles pour les graphiques.

    {
        "timestamps": [str, ...],
        "overall":    [float, ...],
        "per_metric": { metric_name: [float, ...] },
        "grades":     [str, ...],
        "models":     [str, ...],
    }
    """
    history = get_eval_history(model=model, limit=100)
    history = list(reversed(history))  # chronological order

    timestamps = [h["timestamp"][:16].replace("T", " ") for h in history]
    overall    = [h["overall_score"] for h in history]
    grades     = [h["grade"] for h in history]
    models     = [h["model"].split("/")[-1] for h in history]

    # Collect all metric names
    metric_names: set[str] = set()
    for h in history:
        for m in h.get("metrics", []):
            metric_names.add(m["name"])

    per_metric: dict[str, list[float]] = {name: [] for name in metric_names}
    for h in history:
        run_metrics = {m["name"]: m["score"] for m in h.get("metrics", [])}
        for name in metric_names:
            per_metric[name].append(run_metrics.get(name, 0.0))

    return {
        "timestamps": timestamps,
        "overall":    overall,
        "per_metric": per_metric,
        "grades":     grades,
        "models":     models,
    }


def get_model_comparison_over_time() -> dict[str, dict]:
    """
    Retourne les séries temporelles groupées par modèle.
    { model_short_name: { "timestamps": [...], "overall": [...] } }
    """
    all_models = get_models_with_history()
    result = {}
    for model in all_models:
        ts = get_time_series(model=model)
        short = model.split("/")[-1]
        result[short] = {
            "timestamps": ts["timestamps"],
            "overall":    ts["overall"],
            "grades":     ts["grades"],
        }
    return result