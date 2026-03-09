# JOURNAL DE DÉVELOPPEMENT
## Projet 13 — Extracteur de Données de Formulaires

**Auteur :** Étudiant Master IA  
**Durée estimée :** 6h de développement  
**Date de début :** Mars 2026

---

## Séance 1 — Architecture et configuration (1h)

### Objectif
Définir la structure du projet et configurer l'environnement de travail.

### Décisions d'architecture

**Choix du LLM :** Mistral AI `mistral-large-latest`
- Choisi pour ses excellentes performances en extraction structurée
- Support natif du JSON en output
- API simple via le SDK Python officiel `mistralai`
- `temperature=0.0` pour des extractions déterministes

**Choix de la base de données :** SQLite
- Pas de serveur à configurer, fichier local portable
- Sufficient pour les volumes d'un projet académique
- Stockage du JSON complet dans une colonne TEXT (schema flexible)

**Séparation des responsabilités :**
```
config.py    → Schéma, constantes, prompt template
extract.py   → Lecture fichier + appel Mistral + parsing JSON
validate.py  → Validateurs métier (email, téléphone, date)
database.py  → CRUD SQLite
app.py       → UI Streamlit + orchestration du pipeline
```

### Réflexions sur le schéma d'extraction
Le prompt doit demander à Mistral deux choses simultanément :
1. Les valeurs extraites (ou `null` si absent)
2. Un score de confiance par champ (0 à 1)

Solution retenue : un JSON avec deux clés `extracted_data` et `confidence`.

**Difficulté anticipée :** Mistral peut parfois répondre avec des balises markdown
````json ... ```` — ajout d'un nettoyage regex dans `parse_extraction_response()`.

---

## Séance 2 — Module d'extraction (1h30)

### Fichier : `extract.py`

#### Lecture des fichiers
- TXT : décodage UTF-8, fallback Latin-1 (encodage courant des formulaires FR)
- PDF : utilisation de `pypdf` (successeur de PyPDF2, mieux maintenu)
- Import conditionnel de `pypdf` pour éviter l'erreur si non installé

#### Appel à l'API Mistral
```python
client = Mistral(api_key=api_key)
response = client.chat.complete(
    model=MISTRAL_MODEL,
    messages=[...],
    temperature=0.0,
    max_tokens=1000
)
```
`temperature=0.0` est crucial : des extractions identiques sur le même formulaire.

#### Robustesse du parsing JSON
Cas gérés :
- Markdown code blocks (` ```json ... ``` `) → nettoyage regex
- Réponse sans wrapper `extracted_data` → reconstruction
- Scores de confiance manquants → défaut 0.5
- Valeurs textuelles "null", "N/A", "" → normalisées en `None` Python

#### Leçon apprise
Il faut systématiquement tester la robustesse du parsing. Mistral peut légèrement
varier son format de sortie selon les versions. La fonction `parse_extraction_response`
gère 4 cas de malformation différents.

---

## Séance 3 — Module de validation (45min)

### Fichier : `validate.py`

#### Règles de validation implémentées

| Règle | Implémentation |
|---|---|
| Email | Regex RFC 5322 simplifié |
| Téléphone | Regex `^[0-9]{10}$` |
| Date | Regex `^\d{4}-\d{2}-\d{2}$` + `datetime.strptime` |
| Champ requis | Vérification `None` ou chaîne vide |
| Confiance faible | `score < CONFIDENCE_THRESHOLD (0.5)` |

#### Logique de statut

```
needs_review = True si :
  → Champ requis absent
  → Format invalide (email, téléphone, date)
  → Confiance < 0.5 pour un champ présent

status = "incomplete"  si champ REQUIS manquant
status = "invalid"     si format incorrect (mais requis présent)
status = "valid"       sinon (aucune erreur)
```

**Note :** Les warnings (confiance faible) ne changent pas le `status` mais
activent `needs_review`. C'est une distinction importante : un formulaire peut
être `valid` tout en nécessitant une vérification humaine.

---

## Séance 4 — Module de base de données (45min)

### Fichier : `database.py`

#### Schéma SQLite
```sql
CREATE TABLE formulaires (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    extraction_id TEXT    UNIQUE NOT NULL,
    timestamp     TEXT    NOT NULL,
    source_file   TEXT,
    data_json     TEXT    NOT NULL,  -- JSON complet
    status        TEXT    NOT NULL CHECK(status IN ('valid', 'incomplete', 'invalid')),
    needs_review  INTEGER NOT NULL DEFAULT 0,
    created_at    TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
)
```

#### Choix de conception : stocker le JSON complet
Plutôt que de créer plusieurs tables (une par champ), le JSON complet est stocké
dans la colonne `data_json`. Avantages :
- Flexibilité : le schéma peut évoluer sans migration de base
- Simplicité : une seule requête pour récupérer tout le contexte
- Pertinent pour un projet académique (volumes faibles)

#### Gestion des erreurs SQLite
- `IntegrityError` sur `extraction_id` dupliqué → retourne `False` (pas d'exception)
- Pattern `try/except/finally` systématique avec `conn.close()` garanti

---

## Séance 5 — Interface Streamlit (1h30)

### Fichier : `app.py`

#### Structure en 3 onglets
1. **📤 Nouvelle Extraction** : upload + pipeline ETL + résultats
2. **📚 Historique** : liste filtrée avec export et suppression
3. **📊 Statistiques** : métriques et graphique de répartition

#### Retour visuel du pipeline
Utilisation de `st.status()` pour afficher les 3 étapes en temps réel :
```python
with st.status("🔄 Pipeline ETL en cours...", expanded=True) as status:
    st.write("📂 Étape 1/3 — EXTRACT...")
    # ... extraction ...
    st.write("🔍 Étape 2/3 — TRANSFORM...")
    # ... validation ...
    st.write("💾 Étape 3/3 — LOAD...")
    # ... sauvegarde ...
    status.update(label="✅ Terminé !", state="complete")
```

#### Signalement clair de la clé API manquante
Vérification active à deux endroits :
1. Sidebar : indicateur permanent (vert/rouge)
2. Au clic sur "Extraire" : message d'erreur détaillé avec instructions

#### Badges de confiance colorés
```
🟢 ≥ 90%  — Information claire
🟡 ≥ 70%  — Probablement correct
🟠 ≥ 50%  — Incertitude modérée
🔴 < 50%  — À vérifier impérativement
```

---

## Bilan et rétrospective

### Ce qui a bien fonctionné
- La séparation en 4 modules distincts facilite les tests et la maintenance
- `temperature=0.0` sur Mistral donne des résultats cohérents et reproductibles
- Le stockage JSON complet en SQLite évite les migrations lors d'ajout de champs
- `st.status()` offre un retour visuel agréable sur le déroulement du pipeline

### Difficultés rencontrées
- **Parsing JSON Mistral** : Mistral ajoute parfois des balises markdown ou du texte
  autour du JSON. Solution : nettoyage préventif + fallback regex.
- **Encodages fichiers TXT** : Les formulaires français peuvent être en UTF-8 ou
  Latin-1. Solution : essai UTF-8 avec fallback Latin-1.
- **Compatibilité Python 3.8** : La syntaxe `list[dict]` et `dict | None` dans les
  annotations de type n'est native qu'en Python 3.10+.
  Solution : `from __future__ import annotations` dans chaque module.

### Améliorations possibles (hors scope MVP)
- Support OCR pour formulaires scannés (Tesseract ou service cloud)
- Chunking pour formulaires > 3000 caractères
- Tests unitaires automatisés (pytest)
- Déploiement Streamlit Cloud
- Authentification et espace multi-utilisateurs
- Support d'autres formats (DOCX, HTML, emails)
- Schéma configurable depuis l'interface (sans modifier config.py)

---

## Commandes utiles

```bash
# Lancer l'application
streamlit run app.py

# Lancer avec reload automatique (développement)
streamlit run app.py --server.runOnSave true

# Inspecter la base de données
sqlite3 formulaires.db "SELECT extraction_id, status, needs_review FROM formulaires;"

# Vider la base (reset complet)
sqlite3 formulaires.db "DELETE FROM formulaires;"

# Réinstaller les dépendances
pip install -r requirements.txt --upgrade
```

---

*Journal tenu du 9 mars 2026*
