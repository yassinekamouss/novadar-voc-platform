# NovaDar — Voice of Customer (VoC) Decision Intelligence Platform

![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-1B365D?logo=python&logoColor=white)
![PostgreSQL 16 + pgvector](https://img.shields.io/badge/PostgreSQL_16-pgvector-336791?logo=postgresql&logoColor=white)
![dbt Core](https://img.shields.io/badge/dbt_Core-49_Models_%7C_48_Tests-FF694B?logo=dbt&logoColor=white)
![FastAPI + MLflow](https://img.shields.io/badge/MLOps-FastAPI_%2B_MLflow-009688?logo=fastapi&logoColor=white)
![Streamlit + Gemini](https://img.shields.io/badge/BI_%26_Agent_IA-Streamlit_%2B_Gemini-FF4B4B?logo=streamlit&logoColor=white)

Plateforme décisionnelle intelligente de bout en bout (**Data Engineering · Kimball Data Warehouse · NLP MLOps · Conversational BI & Supervised ReAct Agent**) construite pour analyser et piloter la satisfaction client omnicanale (**Voix du Client**) d'une enseigne de distribution (**NovaDar** : e-commerce, mobile, 6 magasins, ~308 000 lignes de ventes, 34 500 avis, 33 000 réponses NPS, 20 400 tickets SAV).

---

## Points Forts d'Architecture & d'Ingénierie

* **Entrepôt Dimensionnel Kimball en Constellation (`dbt Core` + `PostgreSQL 16`)** :
  * **9 dimensions** (dont 2 historisées en **SCD Type 2 à clés de substitution déterministes stables** : fournisseur produit et segment annuel de fidélité client) et **7 tables de faits** (transactionnelles, instantanés cumulatifs multi-rôles temporels, instantané périodique mensuel).
  * **Table de pont pondérée (`pont_verbatim_theme`, $w_{i,t} = 1/K_i$)** résolvant la relation plusieurs-à-plusieurs entre verbatims et thèmes sans aucun double comptage analytique.
* **Pipeline ELT Résilient & Publication Atomique « Bleu / Vert »** :
  * Zone de transit **Bronze Parquet** partitionnée par date, dédoublonnage cryptographique **SHA-256**, garde-fous automatiques (fichiers vides, ruptures de contrat de schéma, chutes anormales de volume avec validation humaine tracée par le Data Steward).
  * Construction et validation (`48 tests dbt`) dans des schémas isolés `*_build`, suivies d'un `ALTER SCHEMA ... RENAME` en **une transaction SQL unique** garantissant zéro lecture intermédiaire invalide.
* **Gouvernance, Conformité RGPD / Loi 09-08 & Sécurité PostgreSQL** :
  * Résolution d'entités **MDM** client, pseudonymisation irréversible SHA-256 et masquage automatique par expressions régulières (`[TÉLÉPHONE]`, `[COURRIEL]`) de tous les textes libres vérifié par test bloquant.
  * Rôles SQL au moindre privilège (`bi_lecteur`, `assistant_lecteur`, `resp_<region>`) restreints exclusivement à la couche `semantique` avec **filtrage régional au niveau des lignes (`security_barrier`)** directement dans PostgreSQL.
* **Intelligence Textuelle Multi-Label en Production (`MLflow` + `FastAPI`)** :
  * Classifieur hybride lexical + sous-lexical (`char_wb` 3–5g) calibré par validation croisée (**F1 macro > 0,90** sur 9 thèmes), servi en **< 15 ms** avec ses termes contributifs, audit automatique du bruit d'annotation et surveillance hebdomadaire de dérive par indice **PSI**.
* **Assistant BI Conversationnel & Agent ReAct Supervisé (`Gemini` + `Pydantic` + `Streamlit`)** :
  * **Zéro SQL généré par le LLM** : traduction en requête sémantique JSON validée par **Pydantic**, compilée de manière déterministe en SQL lecture seule.
  * Génération dynamique de spécifications **Vega-Lite v5 / Plotly** validées, outil mathématique `decomposer_ecart` (effet volume vs effet taux), **RAG hybride (BM25 + cosinus RRF)** filtré par droits RBAC *avant* recherche, neutralisation des injections de prompt, **contrôleur automatique anti-hallucination** des nombres/citations et validation humaine journalisée.

---

## Architecture Globale

```mermaid
flowchart LR
    S["Sources Brutes\nCSV, JSONL, Markdown"] --> I["Ingestion Contrôlée\nSHA-256 · Bronze Parquet · raw.*"]
    I --> DBT["dbt Core (Bleu/Vert)\nargent -> or (Kimball SCD2 + Pont) -> semantique"]
    DBT <--> ML["NLP MLOps\nMLflow · FastAPI · Dérive PSI"]
    DBT --> BI["Streamlit BI (3 Niveaux)\nStratégique BSC · Tactique · Opérationnel"]
    DBT --> AGT["Assistant Gemini & Agent ReAct\nJSON Pydantic -> Graphique + Synthèse Contrôlée"]
```

---

## Démarrage Rapide (Docker)

### 1. Configuration de l'environnement
```bash
cp .env.example .env
# Renseigner GEMINI_API_KEY dans .env (fichier ignoré par Git)
```

### 2. Lancement de la base PostgreSQL 16 (`pgvector`) et construction complète
```bash
# Démarrer PostgreSQL 16 + pgvector (initialise automatiquement les 6 schémas et les rôles RBAC)
docker compose up -d postgres

# Générer le jeu de données déterministe et valider les 20 repères officiels
python scripts/generer_donnees.py
python scripts/verifier_reperes.py

# Exécuter la chaîne complète via le conteneur applicatif (Ingestion -> NLP -> dbt Bleu/Vert -> Dérive PSI)
docker run --rm --network novadar-voc-platform_default --env-file .env -v "${PWD}:/app" \
  -e POSTGRES_HOST=novadar-postgres \
  -e VOC_DSN="host=novadar-postgres port=5432 dbname=novadar user=voc_admin password=voc_pipeline_dev" \
  novadar-voc-app:latest bash -c "\
    python -m ingestion.extraire historique && \
    python -m ingestion.extraire nuits 2026-01-01 2026-02-02 && \
    python -m ingestion.extraire forcer tickets 'nouvel outil de support, compte rendu du 21/01/2026' && \
    python -m ingestion.extraire nuits 2026-02-03 2026-02-28 && \
    python -m ml.entrainer && \
    python orchestrer.py --reconstruction-complete && \
    python -m ml.derive"

# Démarrer le microservice FastAPI (:8000) et l'application Streamlit BI & Assistant (:8501)
docker compose up -d nlp-api bi-assistant
```

* **Application Streamlit (Tableaux de bord BI & Assistant IA)** : http://localhost:8501
* **Documentation interactive OpenAPI du microservice NLP (`FastAPI`)** : http://localhost:8000/docs

### 3. Exécution des suites de tests automatisés (`pytest` + `dbt test`)
```bash
docker run --rm --network novadar-voc-platform_default --env-file .env -v "${PWD}:/app" \
  -e POSTGRES_HOST=novadar-postgres \
  -e VOC_DSN="host=novadar-postgres port=5432 dbname=novadar user=voc_admin password=voc_pipeline_dev" \
  -e VOC_DSN_BI="host=novadar-postgres port=5432 dbname=novadar user=bi_lecteur password=voc_bi_readonly" \
  -e VOC_DSN_ASSISTANT="host=novadar-postgres port=5432 dbname=novadar user=assistant_lecteur password=voc_assistant_readonly" \
  novadar-voc-app:latest pytest
```

---

## Structure du Dépôt et Documentation

| Dossier / Document | Description |
|---|---|
| [`docs/gouvernance_et_kpi.md`](docs/gouvernance_et_kpi.md) | Matrice des 14 besoins analytiques, fiches des 8 KPI (BSC), arbitrages MDM et conformité Loi 09-08 |
| [`docs/modelisation_kimball.md`](docs/modelisation_kimball.md) | Fiches processus Kimball, matrice de bus, SCD Type 2 à clés stables et table de pont pondérée |
| [`docs/architecture.md`](docs/architecture.md) | Architecture en 7 couches, justification des choix technologiques, bascule Bleu/Vert et flux sécurisé Agent |
| [`docs/catalogue_olap.md`](docs/catalogue_olap.md) | Définition des 3 cubes, diagnostic OLAP en 6 opérations, drill-across, 12 scripts SQL (`bi/olap/`) et DAX/MDX |
| [`docs/fiche_modele_nlp.md`](docs/fiche_modele_nlp.md) | Model Card du classifieur multi-label calibré, erreurs d'annotation, surveillance PSI et usages exclus |
| [`docs/note_direction_generale.md`](docs/note_direction_generale.md) | Note exécutive d'une page à la Directrice Générale (causes quantifiées et allocation du budget de 1,5 MDH) |
| [`docs/rapport_solution.md`](docs/rapport_solution.md) | Rapport complet de solution métier et décisionnelle |
| [`docs/rapport_technique.md`](docs/rapport_technique.md) | Rapport complet d'ingénierie logicielle, de sécurité et de tests |
| `ingestion/` & `orchestrer.py` | Extraction incrémentale contrôlée, archivage Bronze Parquet et publication atomique Bleu/Vert |
| `dwh/` | Projet `dbt Core` complet (`argent`, `or`, `semantique`, macros, seeds et 48 tests de qualité) |
| `ml/` & `api/` | Entraînement MLflow, scoring batch vectorisé, surveillance de dérive PSI et microservice FastAPI |
| `bi/` & `assistant/` & `analytics/` | Tableaux de bord Streamlit 3 niveaux, compilateur sémantique Pydantic, générateur Vega-Lite/Plotly, Agent ReAct Gemini, banc des 40 questions et optimisation linéaire MILP |
