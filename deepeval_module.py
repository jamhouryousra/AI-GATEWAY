# deepeval_module.py - Évaluation de la qualité d'extraction
# =============================================================
# Projet 13 : Extracteur de Données de Formulaires
#
# Métriques implémentées :
#   1. Faithfulness       — Les valeurs extraites sont-elles présentes dans le texte source ?
#   2. Schema Compliance  — Tous les champs requis sont-ils tentés ?
#   3. Format Validity    — Les valeurs respectent-elles les formats attendus ?
#   4. Confidence Calibration — Les scores de confiance sont-ils cohérents ?
#   5. GEval (LLM-as-judge) — Évaluation globale par le modèle lui-même (optionnel)

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

# ── Try to import deepeval (optional dependency) ──
try:
    from deepeval import evaluate as deepeval_evaluate
    from deepeval.metrics import GEval
    from deepeval.test_case import LLMTestCase, LLMTestCaseParams
    DEEPEVAL_AVAILABLE = True
except ImportError:
    DEEPEVAL_AVAILABLE = False
    logger.info("deepeval non installé — métriques LLM-as-judge désactivées. "
                "Installez avec : pip install deepeval")


# ──────────────────────────────────────────────────────────
# DATA STRUCTURES
# ──────────────────────────────────────────────────────────

@dataclass
class MetricResult:
    name: str
    score: float          # 0.0 → 1.0
    passed: bool
    reason: str
    details: dict = field(default_factory=dict)


@dataclass
class EvalReport:
    model: str
    overall_score: float
    metrics: list[MetricResult]
    source_text_length: int
    fields_found: int
    fields_total: int

    @property
    def grade(self) -> str:
        if self.overall_score >= 0.85: return "A"
        if self.overall_score >= 0.70: return "B"
        if self.overall_score >= 0.55: return "C"
        if self.overall_score >= 0.40: return "D"
        return "F"

    @property
    def grade_color(self) -> str:
        return {
            "A": "#10b981", "B": "#06b6d4",
            "C": "#f59e0b", "D": "#f97316", "F": "#ef4444",
        }.get(self.grade, "#64748b")


# ──────────────────────────────────────────────────────────
# METRIC 1 — FAITHFULNESS
# Check: extracted values are actually present in source text
# ──────────────────────────────────────────────────────────

def metric_faithfulness(
    extracted_data: dict,
    source_text: str,
) -> MetricResult:
    """
    For each non-null extracted value, check if it appears (or a normalised
    form of it) can be found in the source text.
    """
    source_lower = source_text.lower()
    faithful_count = 0
    total_found = 0
    unfaithful_fields: list[str] = []

    for field, value in extracted_data.items():
        if value is None:
            continue
        total_found += 1
        val_str = str(value).lower().strip()

        # Exact match
        if val_str in source_lower:
            faithful_count += 1
            continue

        # Partial match — check key tokens (useful for addresses, names)
        tokens = [t for t in re.split(r"[\s,.\-@]+", val_str) if len(t) > 2]
        matches = sum(1 for t in tokens if t in source_lower)
        if tokens and matches / len(tokens) >= 0.6:
            faithful_count += 1
        else:
            unfaithful_fields.append(field)

    score = faithful_count / total_found if total_found > 0 else 1.0
    passed = score >= 0.75

    reason = (
        f"{faithful_count}/{total_found} valeurs trouvées dans le texte source."
        + (f" Champs suspects : {', '.join(unfaithful_fields)}" if unfaithful_fields else "")
    )

    return MetricResult(
        name="Faithfulness",
        score=round(score, 3),
        passed=passed,
        reason=reason,
        details={"unfaithful_fields": unfaithful_fields, "total_found": total_found},
    )


# ──────────────────────────────────────────────────────────
# METRIC 2 — SCHEMA COMPLIANCE
# Check: all required fields are present (not null)
# ──────────────────────────────────────────────────────────

def metric_schema_compliance(
    extracted_data: dict,
    schema: dict,
) -> MetricResult:
    required_fields = [f for f, p in schema.items() if p.get("required")]
    missing = [f for f in required_fields if not extracted_data.get(f)]
    optional_found = sum(
        1 for f, p in schema.items()
        if not p.get("required") and extracted_data.get(f)
    )
    optional_total = sum(1 for p in schema.values() if not p.get("required"))

    req_score  = (len(required_fields) - len(missing)) / len(required_fields) if required_fields else 1.0
    opt_score  = optional_found / optional_total if optional_total > 0 else 1.0
    score      = req_score * 0.7 + opt_score * 0.3
    passed     = len(missing) == 0

    reason = (
        (f"Champs requis manquants : {', '.join(missing)}." if missing else "Tous les champs requis présents.")
        + f" Champs optionnels : {optional_found}/{optional_total}."
    )

    return MetricResult(
        name="Schema Compliance",
        score=round(score, 3),
        passed=passed,
        reason=reason,
        details={"missing_required": missing, "optional_found": optional_found},
    )


# ──────────────────────────────────────────────────────────
# METRIC 3 — FORMAT VALIDITY
# Check: values match their expected formats (email, phone, date)
# ──────────────────────────────────────────────────────────

_EMAIL_RE = re.compile(r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$")
_PHONE_RE = re.compile(r"^[0-9]{10}$")
_DATE_RE  = re.compile(r"^\d{4}-\d{2}-\d{2}$")

def _check_format(field: str, value: str, schema: dict) -> tuple[bool, str]:
    fmt     = schema.get(field, {}).get("format", "")
    pattern = schema.get(field, {}).get("pattern", "")
    if fmt == "email":
        ok = bool(_EMAIL_RE.match(value.strip()))
        return ok, "" if ok else f"email invalide"
    if fmt == "date":
        ok = bool(_DATE_RE.match(value.strip()))
        return ok, "" if ok else f"date hors format ISO 8601"
    if pattern:
        digits = re.sub(r"[\s\-\.]", "", value)
        ok = bool(re.match(pattern, digits))
        return ok, "" if ok else f"format invalide"
    return True, ""


def metric_format_validity(
    extracted_data: dict,
    schema: dict,
) -> MetricResult:
    valid_count  = 0
    total_valued = 0
    invalid: list[str] = []

    for field, value in extracted_data.items():
        if value is None:
            continue
        total_valued += 1
        ok, msg = _check_format(field, str(value), schema)
        if ok:
            valid_count += 1
        else:
            invalid.append(f"{field} ({msg})")

    score  = valid_count / total_valued if total_valued > 0 else 1.0
    passed = len(invalid) == 0
    reason = (
        "Tous les formats sont valides." if not invalid
        else f"Formats invalides : {', '.join(invalid)}."
    )

    return MetricResult(
        name="Format Validity",
        score=round(score, 3),
        passed=passed,
        reason=reason,
        details={"invalid_fields": invalid},
    )


# ──────────────────────────────────────────────────────────
# METRIC 4 — CONFIDENCE CALIBRATION
# Check: confidence scores are coherent with extraction results
# ──────────────────────────────────────────────────────────

def metric_confidence_calibration(
    extracted_data: dict,
    confidence: dict,
    threshold: float = 0.5,
) -> MetricResult:
    """
    Penalises two cases:
      - High confidence (> threshold) but null value (hallucination risk)
      - Low confidence (< threshold) but non-null value (underconfident)
    """
    issues: list[str] = []
    total = len(confidence)
    good  = 0

    for field, score in confidence.items():
        score  = float(score)
        value  = extracted_data.get(field)
        found  = value is not None

        if not found and score > threshold:
            issues.append(f"{field} (confiance={score:.0%} mais valeur=null → risque hallucination)")
        elif found and score < 0.3:
            issues.append(f"{field} (confiance={score:.0%} mais valeur présente → sous-estimée)")
        else:
            good += 1

    score_val = good / total if total > 0 else 1.0
    passed    = len(issues) == 0
    reason    = (
        "Scores de confiance bien calibrés." if not issues
        else f"Incohérences détectées : {'; '.join(issues)}"
    )

    return MetricResult(
        name="Confidence Calibration",
        score=round(score_val, 3),
        passed=passed,
        reason=reason,
        details={"issues": issues},
    )


# ──────────────────────────────────────────────────────────
# METRIC 5 — GEVAL (LLM-as-judge, requires deepeval)
# ──────────────────────────────────────────────────────────

def metric_geval(
    source_text: str,
    extracted_data: dict,
    api_key: str,
    model_name: str,
) -> MetricResult:
    """
    Uses deepeval GEval with the OpenRouter model as judge.
    Falls back gracefully if deepeval is not installed.
    """
    if not DEEPEVAL_AVAILABLE:
        return MetricResult(
            name="GEval (LLM-as-judge)",
            score=0.0,
            passed=False,
            reason="deepeval non installé. Lancez : pip install deepeval",
        )

    import os
    os.environ["OPENAI_API_KEY"]  = api_key
    os.environ["OPENAI_API_BASE"] = "https://openrouter.ai/api/v1"

    try:
        correctness = GEval(
            name="Extraction Correctness",
            criteria=(
                "Evaluate whether the extracted JSON data accurately and completely reflects "
                "the information present in the source form. "
                "Penalise: hallucinated values, missed required fields, wrong formats."
            ),
            evaluation_params=[
                LLMTestCaseParams.INPUT,
                LLMTestCaseParams.ACTUAL_OUTPUT,
            ],
            threshold=0.5,
            model=model_name,
        )

        test_case = LLMTestCase(
            input=source_text[:2000],
            actual_output=str(extracted_data),
        )

        correctness.measure(test_case)
        score  = float(correctness.score) if correctness.score is not None else 0.0
        reason = correctness.reason or "Aucune raison fournie."

        return MetricResult(
            name="GEval (LLM-as-judge)",
            score=round(score, 3),
            passed=correctness.is_successful(),
            reason=reason,
        )

    except Exception as e:
        logger.error("GEval error : %s", e)
        return MetricResult(
            name="GEval (LLM-as-judge)",
            score=0.0,
            passed=False,
            reason=f"Erreur GEval : {e}",
        )


# ──────────────────────────────────────────────────────────
# MAIN ENTRYPOINT
# ──────────────────────────────────────────────────────────

def run_evaluation(
    source_text: str,
    extracted_data: dict,
    confidence: dict,
    schema: dict,
    model: str,
    api_key: str | None = None,
    run_geval: bool = False,
    confidence_threshold: float = 0.5,
) -> EvalReport:
    """
    Run all evaluation metrics and return a consolidated EvalReport.

    Args:
        source_text   : Original form text
        extracted_data: {"field": value | None, ...}
        confidence    : {"field": float, ...}
        schema        : EXTRACTION_SCHEMA from config.py
        model         : Model name used for extraction
        api_key       : OpenRouter API key (required for GEval only)
        run_geval     : Whether to run the LLM-as-judge metric (costs API credits)
        confidence_threshold: Threshold for calibration check
    """
    metrics: list[MetricResult] = []

    metrics.append(metric_faithfulness(extracted_data, source_text))
    metrics.append(metric_schema_compliance(extracted_data, schema))
    metrics.append(metric_format_validity(extracted_data, schema))
    metrics.append(metric_confidence_calibration(extracted_data, confidence, confidence_threshold))

    if run_geval and api_key:
        metrics.append(metric_geval(source_text, extracted_data, api_key, model))

    # Weighted overall score (GEval counts double if present)
    weights = [1.0, 1.5, 1.0, 0.5] + ([2.0] if run_geval and api_key else [])
    total_w = sum(weights[:len(metrics)])
    overall = sum(m.score * w for m, w in zip(metrics, weights)) / total_w if total_w else 0.0

    fields_total = len(schema)
    fields_found = sum(1 for v in extracted_data.values() if v is not None)

    return EvalReport(
        model=model,
        overall_score=round(overall, 3),
        metrics=metrics,
        source_text_length=len(source_text),
        fields_found=fields_found,
        fields_total=fields_total,
    )


def compare_models(reports: dict[str, EvalReport]) -> dict:
    """
    Given {model_name: EvalReport}, return a comparison summary.
    """
    if not reports:
        return {}

    best_model = max(reports, key=lambda m: reports[m].overall_score)
    summary = {
        "best_model": best_model,
        "scores":     {m: r.overall_score for m, r in reports.items()},
        "grades":     {m: r.grade for m, r in reports.items()},
        "per_metric": {},
    }

    metric_names = [m.name for m in next(iter(reports.values())).metrics]
    for mname in metric_names:
        summary["per_metric"][mname] = {}
        for model, report in reports.items():
            match = next((m for m in report.metrics if m.name == mname), None)
            summary["per_metric"][mname][model] = match.score if match else 0.0

    return summary