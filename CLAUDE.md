# CLAUDE.md — Instructions pour l'agent IA

> Ce fichier est destiné à Claude (Anthropic) pour comprendre l'architecture,
> les conventions et les décisions de ce projet avant de générer du code ou des modifications.

---

## 🎯 Vue d'ensemble du projet

**Nom** : FormAI Extractor  
**Type** : Pipeline ETL automatique — Extract → Transform → Load  
**Contexte** : Projet 13, Master IA — Cours systèmes RAG et pipelines ETL  
**Objectif** : Extraire des données structurées depuis des formulaires textuels (.txt, .pdf)
en utilisant des LLMs via OpenRouter, les valider, les stocker et les évaluer.

---

## 🗂️ Architecture des fichiers

```
AI-GATEWAY/
├── app.py                  # Interface Streamlit principale (POINT D'ENTRÉE)
├── config.py               # Schéma d'extraction, modèles disponibles, prompt template
├── extract.py              # Appels API OpenRouter + parsing JSON + métadonnées
├── validate.py             # Validation email/téléphone/date + règles métier
├── database.py             # SQLite — CRUD extractions (table: formulaires)
├── monitoring.py           # SQLite — tracking appels API (table: api_calls)
├── deepeval_module.py      # Métriques d'évaluation de qualité d'extraction
├── .env                    # Clé API (OPENROUTER_API_KEY) — jamais committé
├── CLAUDE.md               # Ce fichier
├── requirements.txt        # Dépendances Python
├── formulaires.db          # Base SQLite (créée automatiquement)
└── test_formulaire*.txt    # Formulaires de test
```

---

## 🔑 Variables d'environnement

| Variable           | Usage                          | Où la définir |
|--------------------|--------------------------------|---------------|
| `OPENROUTER_API_KEY` | Clé API OpenRouter (accès LLMs) | Fichier `.env` |

**Important** : L'app lit la clé avec `os.getenv("OPENROUTER_API_KEY")`.
Ne jamais hardcoder la clé dans le code. Ne jamais la committer.

---

## 🔌 API utilisée

- **Provider** : OpenRouter (`https://openrouter.ai/api/v1`)
- **Client** : `openai.OpenAI` avec `base_url` personnalisée (compatibilité OpenAI)
- **Modèles disponibles** (définis dans `config.py::AVAILABLE_LLM_MODELS`) :
  - `mistralai/mistral-large`
  - `mistralai/mistral-medium-3`
  - `openai/gpt-4o-mini`
  - `google/gemini-2.0-flash-001`

Pour ajouter un modèle : ajouter son nom dans `AVAILABLE_LLM_MODELS` dans `config.py`.

---

## 🗃️ Base de données SQLite

**Fichier** : `formulaires.db` (chemin dans `config.py::DB_PATH`)

### Table `formulaires`
| Colonne        | Type    | Description                              |
|----------------|---------|------------------------------------------|
| id             | INTEGER | PK auto-incrémentée                      |
| extraction_id  | TEXT    | Unique (ex: `form_20260302_143052`)      |
| timestamp      | TEXT    | ISO 8601                                 |
| source_file    | TEXT    | Nom du fichier uploadé                   |
| data_json      | TEXT    | JSON : {data, confidence, validation}    |
| status         | TEXT    | `valid` / `incomplete` / `invalid`       |
| needs_review   | INTEGER | 0 ou 1                                   |
| created_at     | TEXT    | Date d'insertion                         |

### Table `api_calls` (monitoring)
| Colonne              | Type    | Description                          |
|----------------------|---------|--------------------------------------|
| id                   | INTEGER | PK auto-incrémentée                  |
| timestamp            | TEXT    | ISO 8601                             |
| model                | TEXT    | Nom du modèle OpenRouter             |
| latency_ms           | REAL    | Durée appel API en millisecondes     |
| tokens_input         | INTEGER | Tokens prompt                        |
| tokens_output        | INTEGER | Tokens réponse                       |
| estimated_cost_usd   | REAL    | Coût estimé en USD                   |
| status               | TEXT    | `success` / `error`                  |
| extraction_id        | TEXT    | Référence vers table `formulaires`   |
| error_message        | TEXT    | Message d'erreur si status=error     |

---

## 🧠 Schéma d'extraction

Défini dans `config.py::EXTRACTION_SCHEMA`. Champs actuels :

| Champ           | Requis | Format        |
|-----------------|--------|---------------|
| `nom_complet`   | ✅ Oui | Libre         |
| `email`         | ✅ Oui | RFC 5322      |
| `telephone`     | ❌ Non | 10 chiffres   |
| `date_naissance`| ❌ Non | YYYY-MM-DD    |
| `adresse`       | ❌ Non | Libre         |

Pour ajouter un champ → modifier `EXTRACTION_SCHEMA` dans `config.py`.
Le prompt est auto-généré depuis ce schéma via `extract.py::build_schema_description()`.

---

## 📊 Flux de données (pipeline ETL)

```
Fichier uploadé (.txt / .pdf)
         │
         ▼
[EXTRACT] read_uploaded_file()         ← extract.py
         │
         ▼
[EXTRACT] extract_data()               ← OpenRouter API (LLM)
         │  → extracted_data: dict
         │  → confidence: dict
         │  → meta: {latency_ms, tokens_in, tokens_out, model}
         │
         ▼
[TRANSFORM] validate_extraction()      ← validate.py
         │  → status: valid/incomplete/invalid
         │  → errors, warnings, needs_review
         │
         ├──▶ log_api_call()           ← monitoring.py (tracking)
         │
         ▼
[LOAD] save_extraction()               ← database.py (SQLite)
         │
         ▼
[EVALUATE] run_evaluation()            ← deepeval_module.py (optionnel)
```

---

## 🖥️ Interface Streamlit — Tabs

| Tab | Nom | Contenu |
|-----|-----|---------|
| 1 | Nouvelle Extraction | Upload + pipeline ETL + résultats |
| 2 | Historique | Liste filtrée des extractions passées |
| 3 | Analytiques | Stats globales + bar chart statuts |
| 4 | Comparateur | Extraction multi-modèles côte à côte |
| 5 | Monitoring | Dashboard latence / coût / tokens / erreurs |
| 6 | DeepEval | Évaluation qualité de la dernière extraction |

---

## ✅ Conventions de code

### Retour de `extract_data()` (extract.py)
```python
{
    "extracted_data": {"nom_complet": str | None, ...},
    "confidence":     {"nom_complet": float, ...},      # 0.0 → 1.0
    "meta": {
        "latency_ms":    float,
        "tokens_input":  int,
        "tokens_output": int,
        "model":         str,
    }
}
```

### Retour de `validate_extraction()` (validate.py)
```python
{
    "status":           "valid" | "incomplete" | "invalid",
    "errors":           list[str],
    "warnings":         list[str],
    "missing_required": list[str],
    "needs_review":     bool,
}
```

### Retour de `run_evaluation()` (deepeval_module.py)
```python
EvalReport(
    model="mistralai/mistral-large",
    overall_score=0.87,         # 0.0 → 1.0
    grade="A",                  # A/B/C/D/F
    metrics=[MetricResult(...)],
    fields_found=4,
    fields_total=5,
)
```

---

## 🎨 Style CSS (app.py)

Le projet utilise un design **glassmorphism** dark avec :
- Couleur principale : `#7c3aed` (violet)
- Couleur secondaire : `#06b6d4` (cyan)
- Succès : `#10b981`, Danger : `#ef4444`, Warning : `#f59e0b`
- Polices : `Space Grotesk` (titres), `Inter` (corps)
- Fond : `#080b14`

Ne pas utiliser de composants Streamlit natifs pour les cartes — utiliser `st.markdown(..., unsafe_allow_html=True)`.

---

## ⚠️ Règles importantes

1. **Ne jamais modifier `EXTRACTION_SCHEMA` sans mettre à jour le prompt** dans `config.py::EXTRACTION_PROMPT_TEMPLATE`.
2. **Toujours appeler `init_db()` et `init_monitoring_db()`** au démarrage de l'app.
3. **Le fichier `.env` ne doit jamais être commité** — il est dans `.gitignore`.
4. **`extract_data()` retourne toujours un dict avec les clés `extracted_data`, `confidence` et `meta`** — ne jamais accéder à ces clés sans vérification.
5. **Les scores de confiance sont des floats entre 0.0 et 1.0** — toujours normaliser avec `max(0.0, min(1.0, float(score)))`.
6. **Streamlit re-run** : après une extraction, sauvegarder dans `st.session_state` puis appeler `st.rerun()` pour éviter les doublons.
7. **HTML dans Streamlit** : éviter les f-strings complexes avec du HTML imbriqué — séparer les blocs `st.markdown()` pour éviter la corruption.

---

## 🔧 Commandes utiles

```bash
# Activer l'environnement
venv\Scripts\activate          # Windows
source venv/bin/activate       # Linux/Mac

# Lancer l'app
streamlit run app.py

# Installer les dépendances (avec deepeval optionnel)
pip install -r requirements.txt
pip install deepeval           # optionnel, pour GEval LLM-as-judge

# Réinitialiser la base de données
python -c "import os; os.remove('formulaires.db')"
```

---

## 🚧 Limites connues (scope négatif)

- ❌ OCR d'images scannées
- ❌ Formulaires > 3000 caractères (pas de chunking)
- ❌ Déploiement cloud / authentification
- ❌ GEval sans `pip install deepeval`
- ❌ Coûts API exacts (estimations basées sur tarifs OpenRouter publics)

