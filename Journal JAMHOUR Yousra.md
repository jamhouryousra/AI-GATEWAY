# Journal de Développement — FormAI Extractor
**Projet 13 — Extracteur de Données de Formulaires**

## Introduction

avant ce cours je ne savais pas qu est ce que c est le rag mais au fil des seances ,j ai pu comprendre mais il me fesait la pratique pour bien l assimiler , 
au debut du projet et apres choisir le sujet , je ne savais pas ce que j'allais faire exactement. l'idée du sujet "Extracteur de Données de Formulaires"etait encore vague pour moi et en utilisant un pipeline ETL qui utilise un LLM pour extraire des données depuis des formulaires. C'est en mettant les mains dedans que j'ai compris ce que ça voulait dire concrètement.

Ce journal retrace ce que j'ai vécu, dans l'ordre où je l'ai vécu. Les bons moments, les bugs incompréhensibles, les décisions que j'ai regrettées, et les trucs que je n'aurais pas appris autrement.
*remarque*
vous verrez que tous mes prompts à Claude sont en anglais. C'est la langue dans laquelle je lis la documentation technique, dans laquelle je cherche des solutions, dans laquelle je pense quand je code c'est pour ca que j ai ecris en anglais les prompts.

## Session 1 — Creer le projet
*Push 1 — "first push rag"*

### Ce que je voulais faire

premierement j ai du choisir les technologies que je vais utiliser pour realiser ce projet et d avoir le concept du projet que apres upload d un formulaire texte ou pdf , envoyer ça à un LLM, récupérer les données structurées, les valider, les stocker. L'objectif du premier push était d'avoir quelque chose qui tourne de bout en bout — pas parfait, mais fonctionnel.

### Les décisions d'architecture

La première vraie décision c'était la structure des fichiers. J'aurais pu tout mettre dans `app.py` — c'est tentant avec Streamlit. J'ai résisté et j'ai séparé les responsabilités dès le départ :

```
config.py   → Schéma, constantes, prompt template
extract.py  → Lecture fichier + appel API + parsing JSON
database.py → CRUD SQLite
app.py      → Interface Streamlit + orchestration
```
pour la partie interface de ce projet ,Je suis en parcours Data Engineer, mais j'ai travaillé comme développeur frontend pendant une courte période avant ce master, et cette habitude de vouloir que les interfaces soient propres ne m'a pas quitté. Ce n'était pas du temps "perdu" selon moi. Une interface agréable incite à utiliser l'outil. Et techniquement, ça m'a obligé à comprendre comment Streamlit gère le HTML injecté avec `unsafe_allow_html=True`, ce qui a d'ailleurs causé des bugs au push 3.

**Choix de la base de données** : SQLite. Pas de serveur à configurer, un fichier local portable. J'ai fait un choix de conception important : stocker le JSON complet dans une seule colonne `data_json` plutôt que de créer une table par champ. L'avantage c'est la flexibilité — si le schéma change, pas de migration. L'inconvénient c'est qu'on ne peut pas faire de requêtes SQL sur les champs individuels facilement. Pour ce projet c'était le bon compromis.

**Choix du LLM** : Mistral Large via OpenRouter, avec `temperature=0.0`. Le zéro sur la température c'était non-négociable — je voulais des extractions déterministes. Le même formulaire doit donner le même résultat à chaque fois, sinon les tests ne veulent rien dire.
### Comment j'ai travaillé avec l'IA

J'ai utilisé Claude pour construire chaque module, mais en ayant une idée précise de ce que je voulais avant de demander. Le schéma d'extraction par exemple — j'avais décidé que le LLM devait retourner deux choses en même temps : les valeurs extraites ET un score de confiance par champ, le tout dans un seul JSON :

```json
{
  "extracted_data": { "nom_complet": "...", "email": "..." },
  "confidence":     { "nom_complet": 0.98, "email": 0.95 }
}
```

J'ai demandé à Claude de construire `parse_extraction_response()` en gérant les cas de malformation que j'avais anticipés : balises markdown autour du JSON, réponse sans le wrapper `extracted_data`, scores de confiance manquants. Ce n'était pas un prompt vague — c'était "gère ces 4 cas précis".
et je lui ai demande de me donner des fichiers pour tester l'extraction 


### Ce qui a bloqué

**Le parsing JSON** : Mistral peut répondre avec des ` ```json ... ``` ` autour du JSON, ou du texte avant/après. J'ai dû construire un pipeline de nettoyage : retirer les balises markdown, tenter le parsing direct, puis fallback regex si ça échoue. Ce n'est pas élégant mais c'est robuste.

**Les encodages** : les formulaires français peuvent être en UTF-8 ou Latin-1. J'ai géré ça avec un essai UTF-8 puis fallback Latin-1 — sans ça, les formulaires avec des accents crashaient.

**`python-dotenv` manquant** : j'avais oublié de l'ajouter dans `requirements.txt`. Donc quelqu'un qui clone le projet et fait `pip install -r requirements.txt` obtient un `ModuleNotFoundError` au lancement. Une erreur bête que j'aurais dû attraper.

**La compatibilité Python 3.8** : la syntaxe `str | None` et `list[dict]` dans les annotations de type n'est native qu'en Python 3.10+. Sur 3.8 ça plante. Solution : `from __future__ import annotations` dans chaque module — une seule ligne, mais à ne pas oublier.

### Ce que j'en retiens

Le premier push livrait déjà quelque chose de complet : pipeline ETL en 3 étapes (Extract → Transform → Load), interface 3 tabs, SQLite, validation des données, export JSON. C'était fonctionnel.

Ce que j'ai compris en le construisant c'est que la partie la plus fragile du pipeline c'est le parsing — l'espace entre "le LLM a répondu quelque chose" et "j'ai un dict Python propre". Un LLM ne garantit pas son format de sortie, même avec un prompt très précis. Il faut défendre chaque hypothèse avec du code défensif.

Une erreur que j'ai faite: j'ai pushé le premier commit avec le fichier `.env` dedans — clé API incluse. Je n'y faisais pas attention sur le moment, car c'etait ma premiere fois que je travaillais avec une clé API. Je l'ai réalisé après un mail que j ai recu d openrouter. en conditions réelles ça peut coûter cher — une clé exposée sur GitHub peut être scannée et utilisée en quelques minutes. Depuis je vérifie systématiquement `.gitignore` avant chaque commit.

Pour tester tout ça, j'avais besoin de formulaires. J'aurais pu les écrire moi-même mais j'ai demandé à Claude de les générer — 5 fichiers couvrant des cas différents : un formulaire complet et propre (`test_formulaire.txt`), un avec des champs manquants (`test_formulaire_incomplet.txt`), un avec des formats invalides (`test_formulaire_erreurs.txt`), un invalide (`test_formulaire_invalid.txt`), et un format plus professionnel (`test_formulaire_pro.txt`). C'était une façon rapide d'avoir une couverture de tests sans passer une heure à écrire des fixtures à la main. Je les ai tous inclus dans le push 1 pour que n'importe qui puisse tester l'app immédiatement après le clone.

---
## Session 2 — Ajouter le choix du modèle LLM
*Push 2 — commit `a16079d` — "added LLMs"*

### Ce que je voulais faire

Dans la première version, le modèle était hardcodé dans `config.py` :

```python
MISTRAL_MODEL = "mistralai/mistral-large"
```

 On utilisait toujours Mistral Large, qu'on le veuille ou non. J'avais envie de pouvoir choisir le modèle depuis l'interface — pas pour comparer côte à côte (ça viendra plus tard), juste pour pouvoir switcher rapidement sans toucher au code à chaque fois.

La question qui me motivait : est-ce que `gpt-4o-mini` donne les mêmes résultats que `mistral-large` sur un formulaire simple ? Et si c'est pareil, pourquoi payer plus cher ?

### Comment j'ai travaillé avec l'IA

J'avais une idée précise de ce que je voulais — un `selectbox` Streamlit dans le panneau de schéma à droite, qui passe le modèle choisi à `extract_data()`. J'ai demandé à Claude de me guider sur les 3 fichiers à modifier simultanément.

**Dans `config.py`**, j'ai ajouté la liste des modèles disponibles :

```python
AVAILABLE_LLM_MODELS = [
    "mistralai/mistral-large",
    "mistralai/mistral-medium-3",
    "openai/gpt-4o-mini",
    "google/gemini-2.0-flash-001",
]
```

**Dans `extract.py`**, j'ai rendu le modèle paramétrable sans casser les appels existants :

```python
def extract_data(text: str, api_key: str, model_name: str | None = None) -> dict:
    model_to_use = model_name or MISTRAL_MODEL
```

Le `or MISTRAL_MODEL` comme fallback m'a plu — si on appelle la fonction sans préciser de modèle, elle utilise la valeur par défaut de `config.py`. Ça préserve la rétrocompatibilité.

**Dans `app.py`**, j'ai ajouté `selected_model` dans le `session_state` initial et placé le `selectbox` dans la colonne à droite. L'appel au pipeline est devenu :

```python
extraction_result = extract_data(
    file_content,
    MISTRAL_API_KEY,
    model_name=st.session_state.selected_model,
)
```

### Ce qui a bloqué

Pas de bug cette fois — c'était une modification propre sur 3 fichiers bien isolés. Ce que j'ai dû vérifier par contre : `model_name: str | None = None` nécessite `from __future__ import annotations` pour tourner en Python 3.8. Sans ça, Python 3.8 ne comprend pas la syntaxe union type `str | None`. C'était déjà présent dans `extract.py` grâce au premier push donc ça n'a pas bloqué, mais c'est quelque chose que j'ai noté consciemment.

### Ce que j'en retiens

La vraie décision de cette séance c'était : où mettre la liste des modèles ? Dans `config.py` ou directement dans `app.py` ? J'ai choisi `config.py` parce que c'est le fichier qui centralise tout ce qui est paramétrable — schéma, prompt, seuils, et maintenant modèles disponibles. Si quelqu'un veut ajouter un nouveau modèle demain, il n'a pas à chercher dans le code de l'interface.

Ce push a aussi soulevé une question que je n'avais pas encore : comment savoir *objectivement* si un modèle fait mieux qu'un autre ? Pour l'instant je n'ai pas de réponse — je vois juste les résultats visuellement. C'est ce qui m'a donné envie de construire quelque chose de plus rigoureux pour les prochains pushs.

---

---

## Session 3 — Le Comparateur de Modèles (et les bugs qui vont avec)
*Push 3 — commit `5b5b5e0` — "with comparayeur"*

### Ce que je voulais faire

Depuis la session 2, j'avais la sélection de modèle dans l'extraction normale. Mais c'était encore séquentiel — je changeais de modèle, je relançais, je comparais mentalement les résultats. C'était pas pratique et pas fiable comme méthode de comparaison.

Je voulais quelque chose de plus direct : un même formulaire, plusieurs modèles en parallèle, résultats côte à côte. L'idée concrète : un quatrième onglet "Comparateur" avec des checkboxes pour choisir les modèles, un bouton qui lance tout, et une vue comparative champ par champ avec un badge ⭐ sur le meilleur score.

Ce push a aussi été l'occasion d'ajouter `validate.py` et de corriger un bug dedans qui bloquait depuis le début.
validate.py → Validateurs métier (email, téléphone, date)


### Comment j'ai travaillé avec l'IA

J'ai demandé à Claude d'ajouter le tab Comparateur dans `app.py`. J'ai été assez précis sur ce que je voulais :

> *"I want to add a model comparator tab — upload one file, select many models with checkboxes, run extraction with each, show results side by side with confidence scores and a best score badge"*

Le code généré était fonctionnel dans l'ensemble mais j'ai dû corriger trois bugs en cascade avant que ça tourne vraiment. C'est la session la plus dense en debugging que j'ai eue sur ce projet.

Pour `validate.py`, le bug était là depuis le début mais il ne s'était manifesté que quand j'ai voulu utiliser le comparateur avec validation. J'ai montré l'erreur à Claude et on a corrigé la signature ensemble.

### Les bugs — dans l'ordre où ils sont apparus

**Bug 1 — `NameError: name 'models_ok' is not defined`**

Dès que je chargeais la page avec le nouveau tab, même sans rien faire, j'avais cette erreur. J'ai mis un moment à comprendre pourquoi : `models_ok` était défini à l'intérieur du bloc `if st.session_state.get("cmp_results"):` mais référencé *en dehors* juste après. Au premier chargement, cette condition est fausse, donc `models_ok` n'existe pas encore, et Python explose.

La leçon de Streamlit que j'ai retenue ici : le code s'exécute de haut en bas à chaque interaction, pas juste une fois au démarrage. Ce qui "marche en testant" peut crasher au simple rechargement de page si les variables ne sont pas bien scopées.

Fix : tout le code d'affichage des résultats déplacé à l'intérieur du bloc conditionnel. `st.rerun()` ajouté après la sauvegarde des résultats dans le session state, pour que l'affichage se fasse toujours depuis le state et pas depuis des variables locales qui n'existent plus après le rerun.
**Bug  — `février` et `août` manquants dans validate.py**

En retravaillant `validate.py` pour corriger la signature de fonction, j'ai remarqué autre chose en lisant le dictionnaire des mois français : `"fevrier"` apparaissait deux fois dans la liste, et ni `"février"` avec accent ni `"août"` n'étaient présents. Ça voulait dire que si un formulaire écrivait "15 février 1998" ou "3 août 2001" avec les accents corrects, la date n'était pas reconnue et la validation échouait silencieusement. Le champ passait en erreur sans qu'on comprenne pourquoi — aucun message clair, juste "format de date non reconnu". C'est le genre de bug qu'on ne trouve qu'en lisant le code ligne par ligne. J'ai corrigé le dictionnaire : supprimé le doublon `"fevrier"`, ajouté `"février"` et `"août"` avec leurs accents. Simple à corriger une fois qu'on le voit.

**Bug 2 — le HTML s'affichait en texte brut**

Les cartes de résultat montraient les balises `<div>`, `<span>` directement au lieu de les rendre. La cause : une f-string avec du HTML imbriqué et des valeurs dynamiques contenant des accents ou des guillemets. Quand une valeur extraite contient un `é` ou un `"`, ça corrompt le HTML généré.

J'ai essayé de tout échapper dans la f-string — ça devenait illisible. La vraie solution était plus simple : séparer le badge ⭐ dans un `st.markdown()` distinct, avant la carte, et séparer aussi les branches "valeur trouvée" et "valeur non trouvée" en deux blocs HTML distincts plutôt qu'une f-string conditionnelle imbriquée.

**Bug 3 — le badge ⭐ s'affichait sur toutes les cartes**

Quand tous les modèles retournaient 0% de confiance (ce qui arrive quand l'extraction échoue complètement sur tous), toutes les cartes affichaient le badge "Meilleur" en même temps. La condition `is_best = (score == best_score)` était vraie pour tout le monde puisque `best_score = 0.0`.

Fix simple : `is_best = (score == best_score) and (best_score > 0.0)`. Pas de vainqueur quand tout le monde est à zéro.

**Bug 4 — `validate_extraction()` — mauvaise signature**

Celui-là était là depuis le début mais silencieux. `app.py` appelait :

```python
validate_extraction(extracted_data, confidence, schema, confidence_threshold)
```

Mais `validate.py` ne définissait que :

```python
def validate_extraction(extracted_data: dict, schema: dict) -> dict:
```

Python crashait avec un `TypeError` dès qu'on lançait une extraction. J'ai corrigé `validate.py` pour accepter les 4 paramètres dans le bon ordre, et j'en ai profité pour améliorer le parsing des dates : les mois en français ("janvier", "février"...) sont maintenant reconnus et convertis en numéros avant le parsing. C'est un détail mais les formulaires français utilisent souvent "15 janvier 1998" comme format de date.

### Ce que j'en retiens

Ce push m'a appris deux choses importantes sur Streamlit :

Premièrement, initialiser **toutes** les clés dans le session state au démarrage, sans exception. J'avais oublié `cmp_results` et `cmp_filename`. Ce genre d'oubli ne se voit pas au premier test mais explose quand on navigue entre les tabs dans un ordre différent de celui prévu.

Deuxièmement, ne jamais construire du HTML dynamique dans une seule f-string quand les données viennent de l'utilisateur. Les valeurs extraites peuvent contenir n'importe quoi — guillemets, accents, caractères spéciaux. La solution propre c'est de séparer les blocs et de traiter séparément les cas où la valeur est présente ou absente.

Je ne suis pas complètement satisfait de la façon dont les résultats de comparaison sont affichés — tout est dans `app.py`, ça fait beaucoup. J'aurais pu extraire ça dans une fonction.

---

---

## Session 4 — Monitoring, DeepEval, Évolution et CLAUDE.md
*Push 4 — commit `1e04fba` — "added monitoring deepeval and agent md"*

### Ce que je voulais faire

C'est le push le plus ambitieux. Depuis la session 3, j'avais un pipeline ETL qui fonctionnait et un comparateur qui répondait à "quel modèle extrait quoi". Mais il me manquait trois choses importantes :

Premièrement, je n'avais aucune visibilité sur les coûts et la performance des appels API. Chaque extraction consomme des tokens, prend du temps, peut échouer. Je voulais tracer tout ça.

Deuxièmement, j'avais posé la question qui m'obsédait depuis le push 2 : comment savoir *objectivement* si un modèle fait du bon travail ? Les scores de confiance sont auto-évalués par le modèle lui-même — ce n'est pas fiable. J'avais besoin de métriques externes.

Troisièmement, j'avais besoin de savoir si les scores s'améliorent ou se dégradent dans le temps. Un score isolé ne dit rien. Une tendance, ça dit quelque chose.

En bonus, j'ai créé `CLAUDE.md` — un fichier de documentation destiné à Claude lui-même, pour qu'il comprenne le projet sans avoir à relire tout le code à chaque fois.

### Comment j'ai travaillé avec l'IA

Ce push a été le plus collaboratif avec Claude. J'avais des questions conceptuelles, pas juste "écris ce code".

Pour DeepEval, j'ai commencé par demander :

> *"How can we know if the model is improving or not?"*

La discussion qui a suivi m'a appris quelque chose d'important : il y a une différence entre évaluer la *confiance* (ce que le modèle pense de lui-même) et évaluer la *qualité* (ce qu'on peut vérifier objectivement). On a défini ensemble 4 métriques :

**Faithfulness** — les valeurs extraites sont-elles vraiment dans le texte source ? C'est anti-hallucination. Si le modèle invente un email qui n'existe pas dans le formulaire, ça se voit.

**Schema Compliance** — est-ce que tous les champs requis ont été tentés ? Un modèle peut avoir 95% de confiance mais oublier le champ `nom_complet`.

**Format Validity** — est-ce que les formats sont corrects ? Email avec @, téléphone 10 chiffres, date en ISO 8601. C'est vérifiable par regex, sans avoir besoin de "vérité terrain".

**Confidence Calibration** — la métrique qui m'a le plus surpris. Elle détecte les incohérences : si la confiance est 90% mais la valeur est `null`, il y a un problème. Et si la valeur est présente mais la confiance est 10%, le modèle se sous-estime.

Pour le monitoring, j'ai demandé à Claude de créer `monitoring.py` avec une table SQLite `api_calls` dédiée. Ce qui m'a intéressé ici c'est la question des coûts. Les tarifs OpenRouter sont publics — on peut estimer le coût de chaque appel en tokens × tarif. J'ai découvert que Gemini Flash coûte environ 30 fois moins cher que Mistral Large pour le même nombre de tokens. Est-ce que la différence de qualité le justifie ? C'est maintenant mesurable.

Pour le suivi d'évolution, `eval_tracker.py` sauvegarde chaque score en base et compare le dernier run à la moyenne historique. La règle de tendance qu'on a définie :

```
fenêtre = 3 derniers runs
delta = moyenne(3 derniers) - moyenne(précédents)
si delta > +3%  →   Amélioration
si delta < -3%  →   Régression
sinon           →   Stable
```

J'ai choisi 3 runs intentionnellement. Un seul run raté ne doit pas déclencher une alerte "régression". Trois runs consécutifs en baisse, c'est un vrai signal.

### Ce qui a été compliqué

La vraie difficulté de ce push n'était pas dans un fichier isolé mais dans l'**intégration** de tous les modules ensemble dans `app.py`. Ce fichier est passé de 4 tabs à 7 tabs, de 3 imports à 12 imports, et orchestre maintenant 4 systèmes distincts.

J'ai dû faire attention à plusieurs choses :

L'ordre d'initialisation au démarrage était important. `init_db()`, `init_monitoring_db()`, `init_eval_tracker_db()` — si l'une plante, toute l'app plante. J'ai vérifié que chaque fonction gérait ses propres erreurs SQLite proprement.

Le session state a encore grandi. J'ai ajouté `last_source_text`, `eval_report`, `eval_comparison`, `eval_alerts`, `cmp_eval_reports`. Toutes initialisées en haut du fichier — la leçon du push 3 m'a servi.

Le pipeline ETL s'est enrichi d'une étape automatique : après la sauvegarde SQLite, `run_evaluation()` est appelé automatiquement, puis `save_eval_run()`, `compare_to_baseline()`, `check_alerts()`. L'utilisateur clique sur "Lancer le Pipeline ETL" et obtient automatiquement le score DeepEval, la tendance vs historique, et les alertes éventuelles.

### CLAUDE.md — pourquoi ce fichier

C'est quelque chose que je n'avais pas planifié dès le début mais qui s'est imposé naturellement. Quand on travaille sur un projet avec une IA pendant plusieurs sessions, elle n'a pas de mémoire entre les conversations. À chaque fois que je revenais sur le projet, je devais ré-expliquer l'architecture, les conventions, les décisions passées.

`CLAUDE.md` est une documentation écrite *pour* Claude — les instructions qu'il doit lire avant de générer du code. Il contient l'architecture des fichiers, les conventions de nommage, les règles importantes (ne jamais modifier le schéma sans mettre à jour le prompt, toujours initialiser le session state, etc.), et le flux complet du pipeline.

Ce qui est intéressant c'est que j'ai demandé à Claude d'écrire lui-même ce fichier — de se décrire le contexte dans lequel il allait travailler. Le résultat était précis et complet, plus que ce que j'aurais écrit moi-même.

### Ce que j'en retiens

Ce push m'a appris quelque chose sur la conception logicielle que je n'aurais pas verbalisé avant : **la surveillance d'un système est aussi importante que le système lui-même**. On peut avoir un pipeline ETL qui "fonctionne" et ne pas savoir du tout si la qualité se dégrade, si les coûts explosent, ou si un modèle commence à échouer plus souvent.

Le monitoring + DeepEval + eval_tracker ne font pas partie du "produit" au sens strict. L'utilisateur ne les voit pas dans l'extraction. Mais sans eux, on navigue à l'aveugle.

Je ne suis pas sûr que les seuils d'alerte que j'ai définis (70% pour le score global, 85% pour Schema Compliance...) soient les bons. Ils sont arbitraires, choisis sans données historiques pour les calibrer. C'est quelque chose que je modifierais après avoir accumulé plus de runs réels.

---

## Bilan général du projet

### Ce que ce projet m'a appris

**Sur Streamlit** : le cycle de vie du session state est critique. Une variable référencée avant d'être initialisée explose au rechargement de page, pas au premier test — c'est trompeur. Maintenant je définis systématiquement toutes les clés au démarrage.

**Sur les LLMs** : la confiance auto-rapportée par un modèle n'est pas une mesure de qualité. C'est une auto-évaluation subjective. DeepEval m'a montré qu'on peut construire des métriques objectives sans "vérité terrain" — juste à partir du texte source et du schéma.

**Sur le travail avec l'IA** : les prompts vagues donnent des résultats vagues. La reformulation est un vrai skill. Quand je demandais "ajoute un monitoring", j'obtenais quelque chose de générique. Quand je précisais "je veux tracker latency_ms, tokens_input, tokens_output, estimated_cost_usd, status, par modèle, avec une table SQLite et un dashboard Streamlit avec KPIs et graphiques", j'obtenais exactement ce dont j'avais besoin.

**Sur l'architecture** : retrofitter le monitoring en session 4 était plus difficile que l'intégrer dès le début. J'aurais dû le prévoir dès le push 1. C'est la leçon que je retiens le plus.

### Ce qui reste ouvert

Je ne suis pas satisfait de l'absence de **jeu de test fixe**. Pour mesurer vraiment si un modèle s'améliore, il faudrait des formulaires de test avec les réponses correctes connues à l'avance — ce qu'on appelle une "ground truth". Sans ça, les métriques DeepEval sont utiles mais limitées : elles détectent les anomalies, pas les erreurs subtiles.

Une chose que je veux mentionner : avant de construire le système de monitoring et d'évaluation moi-même, j'ai essayé d'utiliser des outils existants. **LangSmith** d'abord — c'est la solution de traçage de LangChain, très complète sur le papier. J'ai tenté de l'intégrer pour tracker les appels API mais je n'ai pas réussi à le faire tourner correctement avec OpenRouter. La configuration était plus complexe que prévu et les traces ne remontaient pas comme attendu. Ensuite j'ai essayé **Evidently** pour l'évaluation de qualité — c'est un framework Python pour monitorer les modèles de ML. Même résultat : ça ne correspondait pas bien à mon cas d'usage, qui est de l'extraction de texte et pas vraiment de la classification ou de la régression classique. J'aurais pu passer plus de temps à déboguer ces intégrations. J'ai choisi de ne pas le faire et de construire quelque chose de plus simple mais qui correspond exactement à ce dont j'avais besoin. C'est une décision pragmatique que j'assume — parfois construire sa propre solution légère vaut mieux que forcer un outil général à faire quelque chose qu'il n'a pas été conçu pour.

Les **seuils d'alerte** dans `eval_tracker.py` sont arbitraires. Avec 20-30 runs réels on pourrait les calibrer correctement.

Et `app.py` est devenu trop long. 1100 lignes dans un seul fichier c'est difficile à maintenir. Je devrais extraire les tabs dans des modules séparés.

---

*Journal de développement — FormAI Extractor — Projet 13*