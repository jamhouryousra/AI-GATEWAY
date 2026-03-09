# Projet 13 — Extracteur de Données de Formulaires

> **Master IA — Pipeline ETL automatique avec Mistral AI**  
> Extract → Transform → Load | Streamlit · Mistral AI · SQLite

---

## Présentation

Ce projet implémente un **pipeline ETL complet** pour extraire automatiquement des données structurées depuis des formulaires textuels (`.txt`, `.pdf`) en utilisant Mistral AI comme moteur d'extraction.

```
Formulaire (texte/PDF)
        ↓
   [EXTRACT] Mistral AI extrait les champs selon un schéma
        ↓
 [TRANSFORM] Validation (email, téléphone, date, champs requis)
        ↓
    [LOAD] Stockage SQLite + Export JSON
```

---

## Fonctionnalités

| Fonctionnalité | Description |
|---|---|
| 📤 **Upload** | Fichiers `.txt` et `.pdf` |
| 🧠 **Extraction LLM** | Mistral AI extrait 5 champs selon un schéma |
| ✅ **Validation** | Email (regex), téléphone (10 chiffres), date (ISO 8601) |
| 📊 **Score de confiance** | 0 à 1 par champ, calculé par le LLM |
| ⚠️ **Signalement** | Champs manquants, formats invalides, confiance faible |
| 💾 **Stockage SQLite** | Persistance avec statut et flag `needs_review` |
| 📤 **Export JSON** | Téléchargement du résultat complet |
| 📚 **Historique** | Consultation et suppression des extractions passées |
| 📊 **Statistiques** | Répartition par statut, taux de succès |

### Schéma d'extraction

| Champ | Type | Statut | Format |
|---|---|---|---|
| `nom_complet` | string | 🔴 **Requis** | Libre |
| `email` | string | 🔴 **Requis** | RFC 5322 |
| `telephone` | string | ⚪ Optionnel | 10 chiffres |
| `date_naissance` | string | ⚪ Optionnel | YYYY-MM-DD |
| `adresse` | string | ⚪ Optionnel | Libre |

---

## Stack technique

- **Python** 3.8+
- **Streamlit** — Interface web
- **Mistral AI** (`mistral-large-latest`) — Extraction LLM
- **SQLite** — Base de données locale
- **jsonschema** — Validation de schéma
- **pypdf** — Lecture de fichiers PDF
- **pandas** — Statistiques

---

## Installation

### 1. Cloner / ouvrir le projet

```bash
cd projet_rag
```

### 2. Créer un environnement virtuel (recommandé)

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Linux / macOS
source venv/bin/activate
```

### 3. Installer les dépendances

```bash
pip install -r requirements.txt
```

### 4. Configurer la clé API Mistral

Ouvrez `app.py` et modifiez **la ligne 8** :

```python
MISTRAL_API_KEY = "votre_clé_api_mistral_ici"  # ← Remplacez ici
```

> **Obtenir une clé API** : [console.mistral.ai](https://console.mistral.ai)

### 5. Lancer l'application

```bash
streamlit run app.py
```

L'interface s'ouvre automatiquement sur [http://localhost:8501](http://localhost:8501)

---

## Utilisation

### Extraction d'un formulaire

1. **Onglet "📤 Nouvelle Extraction"**
2. Cliquez sur **"Browse files"** et sélectionnez un fichier `.txt` ou `.pdf`
3. Prévisualisez le contenu (optionnel)
4. Cliquez sur **"🚀 Extraire les données"**
5. Consultez les résultats, téléchargez le JSON

### Fichiers de test fournis

| Fichier | Description | Résultat attendu |
|---|---|---|
| `test_formulaire.txt` | Formulaire complet standard | ✅ valid |
| `test_formulaire_incomplet.txt` | Email présent, nom présent, reste absent | ⚠️ incomplete (date, adresse, tél manquants) |
| `test_formulaire_pro.txt` | Fiche candidature avec formats variés | ✅ valid |
| `test_formulaire_erreurs.txt` | Données mal formatées intentionnellement | ❌ invalid |

---

## Structure du projet

```
projet_rag/
│
├── app.py                        # Interface Streamlit (MISTRAL_API_KEY ligne 8)
├── extract.py                    # Extraction avec Mistral AI
├── validate.py                   # Validation des données
├── database.py                   # Gestion SQLite
├── config.py                     # Schéma, configuration, prompt
│
├── requirements.txt              # Dépendances Python
├── README.md                     # Ce fichier
├── JOURNAL.md                    # Journal de développement
│
├── formulaires.db                # Base SQLite (créée automatiquement)
│
└── test_formulaire.txt           # Formulaire de test standard
    test_formulaire_incomplet.txt # Formulaire incomplet
    test_formulaire_pro.txt       # Formulaire professionnel
    test_formulaire_erreurs.txt   # Formulaire avec erreurs volontaires
```

---

## Format de sortie JSON

```json
{
  "extraction_id": "form_20260302_143052",
  "data": {
    "nom_complet": "MARTIN Sophie",
    "email": "sophie.martin@gmail.com",
    "telephone": "0612345678",
    "date_naissance": "1998-05-12",
    "adresse": "15 rue des Lilas, 75012 Paris"
  },
  "validation": {
    "status": "valid",
    "errors": [],
    "warnings": []
  },
  "confidence": {
    "nom_complet": 0.98,
    "email": 0.99,
    "telephone": 0.92,
    "date_naissance": 0.95,
    "adresse": 0.90
  }
}
```

### Statuts possibles

| Statut | Description |
|---|---|
| `valid` | Aucune erreur, tous les champs requis présents |
| `incomplete` | Un ou plusieurs champs **requis** manquants |
| `invalid` | Données présentes mais format incorrect |

### Flag `needs_review`

`needs_review = true` dans les cas suivants :
- Champ requis manquant
- Format invalide (email, téléphone, date)
- Score de confiance < 0.5 pour un champ présent

---

## Base de données SQLite

**Table `formulaires`** :

| Colonne | Type | Description |
|---|---|---|
| `id` | INTEGER PK | Auto-incrémenté |
| `extraction_id` | TEXT UNIQUE | Identifiant unique (ex: `form_20260302_143052`) |
| `timestamp` | TEXT | Date/heure de l'extraction |
| `source_file` | TEXT | Nom du fichier source |
| `data_json` | TEXT | JSON complet (données + confiance + validation) |
| `status` | TEXT | `valid` / `incomplete` / `invalid` |
| `needs_review` | INTEGER | 0 ou 1 |
| `created_at` | TEXT | Date d'insertion |

---

## Personnalisation du schéma

Pour ajouter un nouveau champ à extraire, modifiez `EXTRACTION_SCHEMA` dans `config.py` :

```python
EXTRACTION_SCHEMA = {
    # ... champs existants ...
    "code_postal": {
        "type": "string",
        "pattern": "^[0-9]{5}$",
        "required": False,
        "description": "Code postal français (5 chiffres)"
    }
}
```

---

## Limites connues (Scope négatif)

- ❌ OCR d'images scannées (pas de traitement d'images)
- ❌ Formulaires > 3000 caractères (pas de chunking)
- ❌ Déploiement cloud
- ❌ Authentification utilisateur
- ❌ Interface graphique avancée

---

## Auteur

Projet réalisé dans le cadre du **Master IA** — Cours sur les systèmes RAG et pipelines ETL.
