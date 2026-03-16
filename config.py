# config.py - Configuration et schéma d'extraction
# ==================================================
# Projet 13 : Extracteur de Données de Formulaires

# Modèle OpenRouter à utiliser (format : fournisseur/modèle)
MISTRAL_MODEL = "mistralai/mistral-large"

# Liste des modèles disponibles dans l'interface
AVAILABLE_LLM_MODELS = [
  "mistralai/mistral-large",
  "mistralai/mistral-medium-3",
  "openai/gpt-4o-mini",
  "google/gemini-2.0-flash-001",
]

# Chemin de la base de données SQLite
DB_PATH = "formulaires.db"

# Seuil de confiance minimal (en dessous → needs_review = True)
CONFIDENCE_THRESHOLD = 0.5

# ──────────────────────────────────────────────────────────
# SCHÉMA D'EXTRACTION
# Définit les champs à extraire, leurs types et contraintes
# ──────────────────────────────────────────────────────────
EXTRACTION_SCHEMA = {
    "nom_complet": {
        "type": "string",
        "required": True,
        "description": "Nom et prénom complets de la personne (ex: MARTIN Sophie)"
    },
    "email": {
        "type": "string",
        "format": "email",
        "required": True,
        "description": "Adresse email valide (ex: sophie.martin@gmail.com)"
    },
    "telephone": {
        "type": "string",
        "pattern": "^[0-9]{10}$",
        "required": False,
        "description": "Numéro de téléphone français (10 chiffres, sans espaces ni tirets)"
    },
    "date_naissance": {
        "type": "string",
        "format": "date",
        "required": False,
        "description": "Date de naissance au format ISO 8601 (YYYY-MM-DD, ex: 1998-05-12)"
    },
    "adresse": {
        "type": "string",
        "required": False,
        "description": "Adresse postale complète (numéro, rue, code postal, ville)"
    }
}

# ──────────────────────────────────────────────────────────
# PROMPT D'EXTRACTION
# Template envoyé à Mistral AI pour l'extraction des données
# ──────────────────────────────────────────────────────────
EXTRACTION_PROMPT_TEMPLATE = """Tu es un extracteur de données précis et fiable. \
Extrais les informations du formulaire suivant selon le schéma fourni.

RÈGLES IMPORTANTES :
- Réponds UNIQUEMENT en JSON valide, sans texte supplémentaire, sans markdown, sans ```json
- Pour chaque champ, fournis un score de confiance entre 0 et 1 :
  * 0.9-1.0 : information claire et non ambiguë
  * 0.7-0.9 : information probablement correcte
  * 0.5-0.7 : information extraite avec incertitude
  * 0.0-0.5 : information très incertaine ou absente
- Si un champ n'est pas trouvé, mets null (jamais une chaîne vide)
- Pour les téléphones : retire TOUS les espaces, tirets, points → format 10 chiffres uniquement
- Pour les dates : convertis TOUJOURS en format ISO 8601 (YYYY-MM-DD)
- N'invente JAMAIS de données absentes du formulaire
- Pour les noms : conserve la casse originale

Schéma des champs à extraire :
{schema}

Formulaire à analyser :
{texte_formulaire}

Format de réponse JSON EXACT attendu :
{{
  "extracted_data": {{
    "nom_complet": "valeur ou null",
    "email": "valeur ou null",
    "telephone": "valeur ou null",
    "date_naissance": "valeur ou null",
    "adresse": "valeur ou null"
  }},
  "confidence": {{
    "nom_complet": 0.0,
    "email": 0.0,
    "telephone": 0.0,
    "date_naissance": 0.0,
    "adresse": 0.0
  }}
}}"""

# ──────────────────────────────────────────────────────────
# JSON SCHEMA DE VALIDATION (pour la bibliothèque jsonschema)
# ──────────────────────────────────────────────────────────
JSON_VALIDATION_SCHEMA = {
    "type": "object",
    "properties": {
        "nom_complet": {"type": ["string", "null"]},
        "email": {"type": ["string", "null"]},
        "telephone": {"type": ["string", "null"]},
        "date_naissance": {"type": ["string", "null"]},
        "adresse": {"type": ["string", "null"]}
    }
}
