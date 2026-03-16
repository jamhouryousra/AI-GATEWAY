# extract.py - Extraction des données avec Mistral AI
# =====================================================
# Projet 13 : Extracteur de Données de Formulaires
#
# Ce module gère :
#   1. La lecture des fichiers uploadés (TXT, PDF)
#   2. L'appel à l'API Mistral AI pour l'extraction
#   3. Le parsing et la normalisation de la réponse JSON

from __future__ import annotations

import json
import logging
import re

from openai import OpenAI

from config import EXTRACTION_PROMPT_TEMPLATE, EXTRACTION_SCHEMA, MISTRAL_MODEL

# URL de base d'OpenRouter (API compatible OpenAI)
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────
# LECTURE DES FICHIERS
# ──────────────────────────────────────────────────────────

def read_uploaded_file(uploaded_file) -> str:
    """
    Lit le contenu textuel d'un fichier uploadé via Streamlit.

    Supporte les formats :
        - .txt : lecture directe avec détection UTF-8 / Latin-1
        - .pdf : extraction du texte via pypdf

    Args:
        uploaded_file: Objet UploadedFile de Streamlit

    Returns:
        str: Contenu textuel brut du fichier

    Raises:
        ValueError: Format de fichier non supporté ou fichier corrompu
        ImportError: pypdf non installé pour les PDF
    """
    filename = uploaded_file.name.lower()

    if filename.endswith(".txt"):
        # Essai UTF-8 d'abord, puis Latin-1 (encodage commun des formulaires FR)
        try:
            content = uploaded_file.read().decode("utf-8")
        except UnicodeDecodeError:
            uploaded_file.seek(0)
            content = uploaded_file.read().decode("latin-1")
        logger.info("Fichier TXT lu : %d caractères", len(content))
        return content

    elif filename.endswith(".pdf"):
        try:
            import pypdf  # Import conditionnel pour éviter erreur si non installé
        except ImportError:
            raise ImportError(
                "Le module 'pypdf' est requis pour lire les PDF.\n"
                "Installez-le avec : pip install pypdf"
            )
        try:
            reader = pypdf.PdfReader(uploaded_file)
            pages_text = []
            for i, page in enumerate(reader.pages):
                text = page.extract_text()
                if text and text.strip():
                    pages_text.append(text)
            content = "\n".join(pages_text)
            logger.info(
                "Fichier PDF lu : %d page(s), %d caractères",
                len(reader.pages),
                len(content),
            )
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
    """
    Convertit le schéma Python en description lisible pour le prompt Mistral.

    Exemple de sortie :
        - nom_complet (REQUIS) : Nom et prénom complets
        - email (REQUIS) : Adresse email valide [format: email]
        - telephone (optionnel) : Numéro de téléphone [format: ^[0-9]{10}$]
    """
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
# APPEL À L'API MISTRAL
# ──────────────────────────────────────────────────────────

def extract_data(text: str, api_key: str, model_name: str | None = None) -> dict:
    """
    Envoie le texte du formulaire à Mistral AI et retourne les données extraites.

    Le pipeline :
        1. Construit le prompt avec le schéma et le texte
        2. Appelle l'API Mistral avec temperature=0 (déterministe)
        3. Parse la réponse JSON
        4. Normalise et valide la structure retournée

    Args:
        text     : Contenu textuel du formulaire
        api_key  : Clé API Mistral

    Returns:
        dict avec la structure :
        {
            "extracted_data": {"nom_complet": ..., "email": ..., ...},
            "confidence":     {"nom_complet": 0.98, "email": 0.99, ...}
        }

    Raises:
        ValueError : Si la réponse de Mistral ne peut pas être parsée en JSON
        Exception  : Si l'API Mistral retourne une erreur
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
        temperature=0.0,   # Déterministe : même input → même output
        max_tokens=1000,
    )

    response_text = response.choices[0].message.content
    logger.info("Réponse Mistral reçue : %d caractères", len(response_text))
    logger.debug("Réponse brute Mistral : %s", response_text)

    return parse_extraction_response(response_text)


# ──────────────────────────────────────────────────────────
# PARSING ET NORMALISATION DE LA RÉPONSE
# ──────────────────────────────────────────────────────────

def parse_extraction_response(response_text: str) -> dict:
    """
    Parse la réponse JSON de Mistral et normalise la structure.

    Gère les cas courants de réponses malformées :
        - Balises markdown ```json ... ```
        - JSON imbriqué dans du texte
        - Clés manquantes (extracted_data, confidence)
        - Valeurs vides normalisées en None

    Args:
        response_text: Réponse brute en texte de Mistral

    Returns:
        dict: {"extracted_data": {...}, "confidence": {...}}

    Raises:
        ValueError: Si le JSON ne peut pas être récupéré
    """
    cleaned = response_text.strip()

    # Retirer les balises markdown ` ```json ... ``` ` si présentes
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
        cleaned = cleaned.strip()

    # Tentative de parsing direct
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as e:
        logger.error("Erreur parsing JSON direct : %s", e)
        # Tentative de récupération : chercher un bloc JSON dans la réponse
        json_match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if json_match:
            try:
                data = json.loads(json_match.group())
                logger.warning("JSON récupéré par extraction regex")
            except json.JSONDecodeError:
                raise ValueError(
                    f"Impossible de parser la réponse Mistral en JSON valide.\n"
                    f"Réponse reçue : {cleaned[:500]}"
                ) from e
        else:
            raise ValueError(
                f"Aucun JSON trouvé dans la réponse Mistral.\n"
                f"Réponse reçue : {cleaned[:500]}"
            ) from e

    # ── Reconstruction si Mistral a répondu sans le wrapper attendu ──
    if "extracted_data" not in data:
        logger.warning(
            "Clé 'extracted_data' manquante. Tentative de reconstruction de la structure."
        )
        expected_keys = set(EXTRACTION_SCHEMA.keys())
        if expected_keys.issubset(set(data.keys())):
            # Mistral a répondu directement avec les champs sans wrapper
            data = {
                "extracted_data": {k: data[k] for k in expected_keys},
                "confidence": {k: 0.5 for k in expected_keys},
            }
        else:
            raise ValueError(
                "Structure de réponse Mistral invalide : clé 'extracted_data' introuvable "
                f"et champs attendus absents. Clés reçues : {list(data.keys())}"
            )

    # ── Ajouter des scores de confiance par défaut si manquants ──
    if "confidence" not in data:
        logger.warning("Clé 'confidence' manquante, scores par défaut (0.5) appliqués.")
        data["confidence"] = {k: 0.5 for k in EXTRACTION_SCHEMA.keys()}

    # ── S'assurer que tous les champs du schéma sont présents ──
    for field in EXTRACTION_SCHEMA.keys():
        if field not in data["extracted_data"]:
            data["extracted_data"][field] = None
            logger.warning("Champ '%s' absent de la réponse Mistral → null", field)
        if field not in data["confidence"]:
            data["confidence"][field] = 0.0

    # ── Normaliser les valeurs vides / "null" textuels en None Python ──
    for field, value in list(data["extracted_data"].items()):
        if value in ("", "null", "None", "N/A", "n/a", "-"):
            data["extracted_data"][field] = None

    # ── Normaliser les scores de confiance en float entre 0 et 1 ──
    for field, score in list(data["confidence"].items()):
        try:
            data["confidence"][field] = max(0.0, min(1.0, float(score)))
        except (TypeError, ValueError):
            data["confidence"][field] = 0.0

    found_count = sum(
        1 for v in data["extracted_data"].values() if v is not None
    )
    logger.info(
        "Extraction terminée : %d/%d champs trouvés",
        found_count,
        len(EXTRACTION_SCHEMA),
    )

    return data
