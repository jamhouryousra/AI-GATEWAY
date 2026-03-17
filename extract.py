# extract.py - Extraction des données avec Mistral AI
# =====================================================
# Projet 13 : Extracteur de Données de Formulaires
#
# Ce module gère :
#   1. La lecture des fichiers uploadés (TXT, PDF)
#   2. L'appel à l'API OpenRouter pour l'extraction
#   3. Le parsing et la normalisation de la réponse JSON
#   4. Le retour des métadonnées (latence, tokens) pour le monitoring

from __future__ import annotations

import json
import logging
import re
import time

from openai import OpenAI

from config import EXTRACTION_PROMPT_TEMPLATE, EXTRACTION_SCHEMA, MISTRAL_MODEL

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────
# LECTURE DES FICHIERS
# ──────────────────────────────────────────────────────────

def read_uploaded_file(uploaded_file) -> str:
    filename = uploaded_file.name.lower()

    if filename.endswith(".txt"):
        try:
            content = uploaded_file.read().decode("utf-8")
        except UnicodeDecodeError:
            uploaded_file.seek(0)
            content = uploaded_file.read().decode("latin-1")
        logger.info("Fichier TXT lu : %d caractères", len(content))
        return content

    elif filename.endswith(".pdf"):
        try:
            import pypdf
        except ImportError:
            raise ImportError(
                "Le module 'pypdf' est requis pour lire les PDF.\n"
                "Installez-le avec : pip install pypdf"
            )
        try:
            reader = pypdf.PdfReader(uploaded_file)
            pages_text = []
            for page in reader.pages:
                text = page.extract_text()
                if text and text.strip():
                    pages_text.append(text)
            content = "\n".join(pages_text)
            logger.info("Fichier PDF lu : %d page(s), %d caractères", len(reader.pages), len(content))
            return content
        except Exception as e:
            raise ValueError(f"Erreur lors de la lecture du PDF : {e}") from e

    else:
        raise ValueError(
            f"Format de fichier non supporté : '{filename}'. "
            "Utilisez un fichier .txt ou .pdf"
        )


# ──────────────────────────────────────────────────────────
# CONSTRUCTION DU PROMPT
# ──────────────────────────────────────────────────────────

def build_schema_description(schema: dict) -> str:
    lines = []
    for field, props in schema.items():
        required_label = "REQUIS" if props.get("required") else "optionnel"
        description = props.get("description", "")
        fmt = props.get("format", props.get("pattern", ""))
        line = f"- {field} ({required_label}) : {description}"
        if fmt:
            line += f" [format: {fmt}]"
        lines.append(line)
    return "\n".join(lines)


# ──────────────────────────────────────────────────────────
# APPEL À L'API OPENROUTER
# ──────────────────────────────────────────────────────────

def extract_data(text: str, api_key: str, model_name: str | None = None) -> dict:
    """
    Envoie le texte du formulaire à OpenRouter et retourne les données extraites.

    Returns:
        {
            "extracted_data": {"nom_complet": ..., ...},
            "confidence":     {"nom_complet": 0.98, ...},
            "meta": {
                "latency_ms":    float,   ← durée de l'appel API
                "tokens_input":  int,     ← tokens du prompt
                "tokens_output": int,     ← tokens de la réponse
                "model":         str,     ← modèle utilisé
            }
        }
    """
    model_to_use = model_name or MISTRAL_MODEL

    schema_desc = build_schema_description(EXTRACTION_SCHEMA)
    prompt = EXTRACTION_PROMPT_TEMPLATE.format(
        schema=schema_desc,
        texte_formulaire=text,
    )

    logger.info("Envoi de la requête à OpenRouter (modèle : %s)...", model_to_use)

    client = OpenAI(
        api_key=api_key,
        base_url=OPENROUTER_BASE_URL,
    )

    start_time = time.time()
    response = client.chat.completions.create(
        model=model_to_use,
        messages=[
            {
                "role": "system",
                "content": (
                    "Tu es un expert en extraction de données structurées depuis des formulaires. "
                    "Tu réponds toujours avec du JSON valide, sans aucun texte supplémentaire."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0.0,
        max_tokens=1000,
    )
    latency_ms = (time.time() - start_time) * 1000

    # ── Token usage ──
    tokens_input  = 0
    tokens_output = 0
    if response.usage:
        tokens_input  = response.usage.prompt_tokens     or 0
        tokens_output = response.usage.completion_tokens or 0

    response_text = response.choices[0].message.content
    logger.info(
        "Réponse reçue : %d chars | latency=%.0fms | tokens_in=%d tokens_out=%d",
        len(response_text), latency_ms, tokens_input, tokens_output,
    )

    result = parse_extraction_response(response_text)
    result["meta"] = {
        "latency_ms":    round(latency_ms, 2),
        "tokens_input":  tokens_input,
        "tokens_output": tokens_output,
        "model":         model_to_use,
    }
    return result


# ──────────────────────────────────────────────────────────
# PARSING ET NORMALISATION DE LA RÉPONSE
# ──────────────────────────────────────────────────────────

def parse_extraction_response(response_text: str) -> dict:
    cleaned = response_text.strip()

    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
        cleaned = cleaned.strip()

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as e:
        logger.error("Erreur parsing JSON direct : %s", e)
        json_match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if json_match:
            try:
                data = json.loads(json_match.group())
                logger.warning("JSON récupéré par extraction regex")
            except json.JSONDecodeError:
                raise ValueError(
                    f"Impossible de parser la réponse en JSON valide.\n"
                    f"Réponse reçue : {cleaned[:500]}"
                ) from e
        else:
            raise ValueError(
                f"Aucun JSON trouvé dans la réponse.\nRéponse reçue : {cleaned[:500]}"
            ) from e

    if "extracted_data" not in data:
        logger.warning("Clé 'extracted_data' manquante. Tentative de reconstruction.")
        expected_keys = set(EXTRACTION_SCHEMA.keys())
        if expected_keys.issubset(set(data.keys())):
            data = {
                "extracted_data": {k: data[k] for k in expected_keys},
                "confidence": {k: 0.5 for k in expected_keys},
            }
        else:
            raise ValueError(
                "Structure de réponse invalide : clé 'extracted_data' introuvable. "
                f"Clés reçues : {list(data.keys())}"
            )

    if "confidence" not in data:
        logger.warning("Clé 'confidence' manquante, scores par défaut (0.5) appliqués.")
        data["confidence"] = {k: 0.5 for k in EXTRACTION_SCHEMA.keys()}

    for field in EXTRACTION_SCHEMA.keys():
        if field not in data["extracted_data"]:
            data["extracted_data"][field] = None
        if field not in data["confidence"]:
            data["confidence"][field] = 0.0

    for field, value in list(data["extracted_data"].items()):
        if value in ("", "null", "None", "N/A", "n/a", "-"):
            data["extracted_data"][field] = None

    for field, score in list(data["confidence"].items()):
        try:
            data["confidence"][field] = max(0.0, min(1.0, float(score)))
        except (TypeError, ValueError):
            data["confidence"][field] = 0.0

    found_count = sum(1 for v in data["extracted_data"].values() if v is not None)
    logger.info("Extraction terminée : %d/%d champs trouvés", found_count, len(EXTRACTION_SCHEMA))

    return data