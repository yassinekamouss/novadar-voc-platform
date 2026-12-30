# NovaDar — Plateforme Décisionnelle & Assistant BI Conversationnel « Voix du Client »

![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-1B365D?logo=python&logoColor=white)
![PostgreSQL 16 + pgvector](https://img.shields.io/badge/PostgreSQL_16-pgvector-336791?logo=postgresql&logoColor=white)
![dbt Core](https://img.shields.io/badge/dbt_Core-49_Models_%7C_48_Tests-FF694B?logo=dbt&logoColor=white)
![Airflow](https://img.shields.io/badge/Apache_Airflow-2.10.4-017CEE?logo=apacheairflow&logoColor=white)
![FastAPI + MLflow](https://img.shields.io/badge/MLOps-FastAPI_%2B_MLflow-009688?logo=fastapi&logoColor=white)
![Streamlit + Gemini](https://img.shields.io/badge/BI_%26_Agent_IA-Streamlit_%2B_Gemini-FF4B4B?logo=streamlit&logoColor=white)

Plateforme décisionnelle intelligente de bout en bout (**Data Engineering · Kimball Data Warehouse · NLP MLOps · Conversational BI & Supervised ReAct Agent**) conçue pour analyser et piloter la satisfaction client omnicanale de l'enseigne **NovaDar** (site web, application mobile, 6 magasins physiques, 5 régions ; ~308 500 lignes de ventes, 18 400 retours, 34 500 avis, 33 100 réponses NPS, 20 400 tickets SAV sur 2022–2026).

---

## 1. Problématique Décisionnelle & Constat Résolu

Face à une hausse du taux de retour (**5,2 % → 6,8 %**), une baisse du NPS (**39,9 → 36,6**) et une chute de la note moyenne du petit électroménager (**3,78 → 3,56 / 5**) en 2025, la plateforme démontre quantitativement et textuellement **deux causes racines** et propose l'allocation optimale du budget qualité 2026 de **1 500 000 DH** :

1. **Défaillance industrielle de la gamme Vitalis sous le fournisseur `F07` (61 % de l'effet taux pur / 64 % de la hausse brute)** : suite au transfert `F03 → F07` du `01/03/2025`, le taux de retour des blenders Vitalis passe de **4,7 %** à **22,9 %** (`F07` global à **20,9 %** en 2025), confirmé par l'audit confidentiel de septembre 2025 et les avis `QUAL_PANNE`. **7 489 unités actives** demeurent chez les clients.
2. **Dégradation logistique dans la région Sud (`SahelLog`)** : depuis le `01/07/2025`, la livraison à temps (OTD) au S2 2025 chute de **91,1 % à 70,9 %** (seuil contractuel : 90 %) avec **4,7 %** de colis endommagés, faisant plonger le NPS régional du Sud de **32,6 à 21,2**.
3. **Décision recommandée (Option A — 1 499 100 DH)** : Contrôle réception `F07` (`180 000 DH`) + retour à `AtlasExpress` dans le Sud (`92 700 DH`) + rappel proactif de `2 920` blenders Vitalis (`1 226 400 DH`).

---

## 2. Architecture Technique & Workflow Complet

```mermaid
flowchart TB
    subgraph S["1. Sources Opérationnelles (2022 - fév. 2026)"]
        S1["CSV (FR ; & ISO) : Ventes, Retours, NPS, Tickets, CRM, Référentiels"]
        S2["JSONL : Événements Livraisons, Avis Site & EchoAvis (+ 3 000 annotés)"]
        S3["Markdown : 11 Documents internes (Public, Interne, Confidentiel)"]
    end

    subgraph ING["2. Ingestion & Orchestration (Airflow 2.10 + orchestrer.py)"]
        E1["ingestion/extraire.py : SHA-256, Schéma, Fichier vide, Garde volume 30j + forcer"]
        B1["Zone Bronze immuable (Parquet daté) + Schéma raw.*"]
    end

    subgraph DWH["3. Entrepôt Kimball PostgreSQL 16 + dbt Core (Bascule Atomique Bleu/Vert)"]
        AG["Schéma argent : Typage, Mapping SKU pré-2024, MDM 700 doublons, Notes /5, Masquage PII, Anomalies"]
        OR["Schéma or (Constellation) : 9 Dimensions (2 SCD2 clés stables), 7 Tables de faits"]
        PT["Table de pont pondérée : or.pont_verbatim_theme (poids = 1/K, zéro double comptage)"]
    end

    subgraph ML["4. Intelligence Textuelle & MLOps"]
        TR["ml/entrainer.py : TF-IDF Mots+Char calibré (F1 macro 0,9303) + MLflow + Audit 127 annotations"]
        API["Conteneur FastAPI : novadar-nlp-api (649 MB, non-root, < 200 ms)"]
        DR["ml/derive.py : Surveillance hebdo PSI (alerte rupture Helpdesk v2 & EchoAvis 02/02/2026)"]
    end

    subgraph SEM["5. Couche Sémantique Fermée & Sécurité RBAC/RLS"]
        SM["Schéma semantique (12 vues v_*) : Définition unique des 8 KPI + security_barrier par région"]
    end

    subgraph BI["6. Restitution & Agent IA (Conteneur novadar-bi-assistant : 1,26 GB, non-root)"]
        UI["Streamlit 3 Niveaux : Stratégique BSC, Tactique, Opérationnel"]
        AGT["Assistant BI Gemini + Compilateur Pydantic (Zéro SQL LLM) + Vega-Lite/Plotly + ReAct <= 8 étapes + Contrôleur"]
    end

    S --> E1 --> B1 --> AG --> OR
    OR <--> TR --> API
    TR --> PT --> SM
    OR --> SM
    DR --> SM
    S3 --> AGT
    SM --> UI
    SM --> AGT
```

---

## 3. Aperçu Visuel de la Plateforme

| Tableau de bord Stratégique (BSC) | Assistant BI Conversationnel (Gemini + ReAct) |
|---|---|
| ![Tableau de bord Stratégique BSC](rapport/images/tdb_strategique_bsc.png) | ![Assistant BI Conversationnel](rapport/images/assistant_reponse_causes.png) |

| Lignage Complet `dbt Core` (49 modèles) | Orchestration Nocturne Apache Airflow |
|---|---|
| ![Lignage dbt Core](rapport/images/dbt_lignage.png) | ![DAG Apache Airflow](rapport/images/airflow_dag_success.png) |

---

## 4. Choix d'Ingénierie, Microservices & Quality Gates

### Architecture DevOps Découplée
* **Images multi-stage non-root dédiées** (`USER novadar`, `HEALTHCHECK` natifs) :
  * `novadar-nlp-api` ([api/Dockerfile](api/Dockerfile), **649 MB**) : embarque uniquement FastAPI, Uvicorn, Pydantic, scikit-learn et [ml/inference_utils.py](ml/inference_utils.py) (zéro Streamlit, zéro dbt, zéro MLflow).
  * `novadar-bi-assistant` ([bi/Dockerfile](bi/Dockerfile), **1,26 GB**) : embarque Streamlit, Plotly, Altair, psycopg2, rank-bm25 et l'agent Gemini.
* **Publication Atomique Bleu/Vert** ([orchestrer.py](orchestrer.py)) : construction et validation (`48 tests dbt`) dans `*_build`, suivies d'un `ALTER SCHEMA ... RENAME` transactionnel unique.
* **Choix assumés & Perspectives** :
  * *Qualité* : contrôles d'ingestion Python + 48 tests dbt natifs (au lieu de Great Expectations).
  * *Restitution* : Streamlit + Plotly + RLS PostgreSQL natif (`security_barrier`), accompagné des formules DAX/MDX équivalentes dans [docs/catalogue_olap.md](docs/catalogue_olap.md).
  * *RAG & NLP* : TF-IDF hybride + BM25/RRF en production ; l'extension `pgvector` déjà activée dans PostgreSQL 16 ouvre la voie à l'ajout d'embeddings `sentence-transformers` (arabe/darija) en perspective.

### Résultats des Quality Gates (Vérifiés)
| Suite / Jalon | Résultat mesuré | Ce qui est validé |
|---|---|---|
| **Quality Gate 0** (`verifier_reperes.py`) | **20 / 20 OK** | Exactitude mathématique des données brutes 2024–2025 |
| **dbt Core** (`dbt run` + `dbt test`) | **49 modèles · 48 / 48 tests** | SCD2 F03/F07 (`4,7 %` vs `22,9 %`), zéro PII Loi 09-08, MDM 700 doublons |
| **Apache Airflow 2.10.4** | **0 erreur d'import · DAG `success`** | Exécution nocturne complète des 3 tâches dans `novadar-airflow` |
| **NLP & MLOps** (`ml/entrainer.py`, `derive.py`) | **F1 macro = `0,9303`** ($\ge 0,85$) | 73 696 verbatims scorés, API `< 200 ms`, alerte PSI `9,22` le `02/02/2026` |
| **Suite `pytest` complète** | **51 / 51 PASSED** | 4 incidents 2026, 35 tests RBAC/RLS, atomicité Bleu/Vert, API, Gemini live |
| **Banc d'évaluation Assistant IA** | **39 / 40 (97,5 %)** | 20 graphiques Vega-Lite générés, 5 injections neutralisées, audit F07 protégé |

---

## 5. Démarrage Rapide (Docker Compose)

### 1. Configuration des secrets & construction des images
```bash
cp .env.example .env
# Renseigner GEMINI_API_KEY dans .env (strictement ignoré par Git)

# Construire l'image pipeline/tests et les images microservices découplées
docker build -t novadar-voc-app:latest .
docker compose build
```

### 2. Démarrage de la base et construction complète
```bash
# 1. Base PostgreSQL 16 + pgvector (initialise les 6 schémas et rôles RBAC)
docker compose up -d postgres

# 2. Génération des données brutes et vérification des 20 repères
python scripts/generer_donnees.py
python scripts/verifier_reperes.py

# 3. Ingestion (historique + nuits 2026 + validation Steward), entraînement NLP, dbt Bleu/Vert & PSI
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

# 4. Démarrage des microservices applicatifs (et optionnellement Airflow)
docker compose up -d nlp-api bi-assistant
# Optionnel : docker compose up -d airflow
```

### 3. Accès aux interfaces & Tests
* **Application BI & Assistant IA (Streamlit)** : http://localhost:8501
* **API NLP Swagger (FastAPI)** : http://localhost:8000/docs
* **Apache Airflow UI** *(si démarré)* : http://localhost:8080
* **Catalogue & Lignage `dbt docs`** :
  ```bash
  docker run --rm -p 8081:8081 -v "${PWD}/dwh:/app/dwh" -w /app/dwh novadar-voc-app:latest dbt docs serve --port 8081 --no-browser
  ```
* **Exécution des 51 tests d'intégration et de sécurité** :
  ```bash
  docker run --rm --network novadar-voc-platform_default --env-file .env -v "${PWD}:/app" \
    -e POSTGRES_HOST=novadar-postgres \
    -e VOC_DSN="host=novadar-postgres port=5432 dbname=novadar user=voc_admin password=voc_pipeline_dev" \
    -e VOC_DSN_BI="host=novadar-postgres port=5432 dbname=novadar user=bi_lecteur password=voc_bi_readonly" \
    -e VOC_DSN_ASSISTANT="host=novadar-postgres port=5432 dbname=novadar user=assistant_lecteur password=voc_assistant_readonly" \
    novadar-voc-app:latest pytest
  ```

---

## 6. Organisation du Dépôt

* `rapport/rapport_novadar.tex` & `rapport/images/` : Rapport académique complet prêt à compiler en LaTeX et 8 captures réelles de la plateforme.
* `docs/` : Dossiers techniques détaillés ([gouvernance_et_kpi.md](docs/gouvernance_et_kpi.md), [modelisation_kimball.md](docs/modelisation_kimball.md), [architecture.md](docs/architecture.md), [catalogue_olap.md](docs/catalogue_olap.md), [fiche_modele_nlp.md](docs/fiche_modele_nlp.md), [note_direction_generale.md](docs/note_direction_generale.md), galerie HTML des 40 questions).
* `ingestion/` & `orchestrer.py` & `airflow/dags/` : Extraction contrôlée, archive Bronze Parquet, publication atomique Bleu/Vert et DAG Airflow.
* `dwh/` : Projet `dbt Core` (`argent`, `or`, `semantique`, macros, seeds et 48 tests).
* `ml/` & `api/` : Entraînement MLflow, scoring batch, surveillance PSI et microservice FastAPI.
* `bi/` & `assistant/` & `analytics/` : Tableaux de bord Streamlit, compilateur sémantique Pydantic, générateur Vega-Lite/Plotly, Agent ReAct Gemini et optimisation budgétaire MILP.
* `tests/` : Suite automatisée `pytest` (51 tests).
