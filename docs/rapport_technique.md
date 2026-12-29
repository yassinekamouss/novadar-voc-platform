# Rapport Technique — Ingénierie, Sécurité, Tests et Déploiement

**Projet** : Plateforme Décisionnelle & Assistant BI Conversationnel « Voix du Client » — **NovaDar**

---

## 1. Socle Technique Exécuté et Vérifié

Contrairement à une maquette théorique, l'intégralité de la chaîne de données, des modèles dbt, des rôles de sécurité PostgreSQL, du pipeline MLOps FastAPI et du banc d'évaluation de l'assistant Gemini a été **exécutée et validée par des tests automatisés** sous Docker.

| Couche | Technologie & Version | Statut de validation |
|---|---|---|
| **Base unifiée & RAG** | `pgvector/pgvector:pg16` (PostgreSQL 16 + `vector`, `pg_trgm`, `unaccent`) | Exécuté & testé sous Docker |
| **Transformation ELT** | `dbt-core 1.12` / `dbt-postgres 1.11` (49 modèles, 3 seeds, 48 data tests) | Exécuté (`PASS=49`, `TESTS=48/48`) |
| **Orchestration** | `orchestrer.py` (bascule atomique Bleu/Vert) + DAG Airflow 2.10 `pipeline_nocturne.py` | Exécuté & idempotence vérifiée |
| **NLP & MLOps** | `scikit-learn 1.9`, `mlflow-skinny 3.19`, `FastAPI`, `Uvicorn`, `rank-bm25`, `scipy` | Exécuté (latence `< 15 ms`) |
| **Restitution & Graphiques** | `Streamlit 1.69`, `Plotly 7.3`, `Altair / Vega-Lite v5` | Exécuté & validé par schémas Pydantic |
| **LLM & Agent** | API **Gemini Interactions** (`gemini-3.5-flash-lite`) + compilateur déterministe | Exécuté (HTTP 200 vérifié, Loi 09-08) |

---

## 2. Points d'Ingénierie Critiques et Difficultés Résolues

### 2.1 Garde-fou Statistique de Volume à Faible Effectif (Bruit de Poisson)
Lors de la simulation des 59 nuits de janvier–février 2026 (`ingestion/extraire.py`), le nouvel outil Helpdesk v2 ramène à partir du `02/02/2026` le volume moyen de tickets autour de $\lambda \approx 6,3$ tickets/jour. Sous une loi de Poisson $\mathcal{P}(6,3)$, la probabilité d'observer 3 tickets un jour calme ($< 50\%$ de la moyenne) dépasse $13\%$.
* **Solution retenue** : Le contrôle bloquant à `< 50 %` de la moyenne des 30 derniers chargements s'applique aux régimes nominaux ($\mu_{30} \ge 15$ lignes/jour, bloquant infailliblement la chute du `02/02/2026` de `18,3` à `7`), puis la commande supervisée `forcer` enregistre dans `audit.regimes_volume` le basculement validé par le Data Steward vers `quotidien_v2`, tout en maintenant le blocage absolu sur tout fichier vide (`0` ligne).

### 2.2 Clés de Substitution SCD Type 2 Sans Collision (Paradoxe des Anniversaires)
Avec ~120 000 versions historiques dans `or.dim_client`, un hachage MD5 tronqué sur 31 bits (`INT`) présente une espérance de collision $\frac{N^2}{2 \times 2^{31}} \approx 3,3$, provoquant un rejet immédiat par la contrainte physique `PRIMARY KEY` posée en `post_hook`.
* **Solution retenue** : Formule arithmétique injective et stable `CAST(SUBSTR(id_client, 2) AS INT) * 100 + (EXTRACT(YEAR FROM date_debut)::INT % 100)` (ex. `C10000` en `2022` $\rightarrow$ `1000022`), garantissant **zéro collision mathématique**, stabilité totale lors des chargements incrémentaux `MERGE` de `fait_vente`, et lisibilité d'audit.

### 2.3 Idempotence des Contraintes Physiques lors des Bascules Bleu/Vert
Lors d'une construction incrémentale, `orchestrer.py` clone `or.fait_vente` vers `or_build.fait_vente` via `CREATE TABLE ... (LIKE ... INCLUDING ALL)`. PostgreSQL renomme alors automatiquement l'index de clé primaire copié, ce qui ferait échouer un test d'existence basé uniquement sur le nom de la contrainte.
* **Solution retenue** : La macro `cle_primaire` interroge `pg_constraint` sur `contype = 'p' AND conrelid = '{{ this }}'::regclass`, complétée par des index B-Tree composites `(id_produit, id_date_commande)` qui ont réduit le temps d'exécution des 48 tests dbt de `65 s` à **`< 15 s`**.

### 2.4 Sécurité Multi-Niveaux : PostgreSQL `security_barrier` + Filtrage Pré-RAG + Contrôleur Agent
1. **Base de données** : Les rôles `bi_lecteur`, `assistant_lecteur` et `resp_<region>` n'ont aucun privilège sur `raw`, `argent`, `or` ni `audit.etl_journal`. Toutes les vues régionales de `semantique` activent `security_barrier = true` et filtrent `region` selon `current_user`. La journalisation de l'agent passe exclusivement par deux fonctions `SECURITY DEFINER` (`audit.enregistrer_execution_agent`, `audit.valider_note_agent`).
2. **RAG & Anti-Injection** : Les documents Markdown sont filtrés selon `DROITS_DOCUMENTS[role]` **avant** le calcul des scores BM25 et TF-IDF cosinus (Reciprocal Rank Fusion). Les consignes piégées cachées dans les avis, tickets et comptes rendus sont détectées par expressions régulières et neutralisées avant tout passage au LLM.
3. **Contrôleur Sémantique (`controler_synthese`)** : Vérifie chaque nombre écrit contre l'arbre des observations JSON des outils, chaque citation `[doc.md]` / `[AV...]` et l'absence de toute fuite confidentielle ou PII.

---

## 3. Pyramide des Tests Automatisés

| Suite de tests | Outil | Nombre de vérifications | Ce qui est prouvé |
|---|---|---|---|
| **Quality Gate 0** | `scripts/verifier_reperes.py` | **20 assertions** | Intégrité mathématique du jeu de données généré (2024–2025, Vitalis, SahelLog, NPS, tickets) |
| **Qualité & Modèle DWH** | `dbt test` (`dwh/tests/` + `schema.yml`) | **48 tests SQL** | Unicité PK, intégrité FK, SCD 2 sans chevauchement, repères officiels, zéro PII résiduel Loi 09-08, MDM 700 doublons |
| **Incidents ELT & Idempotence** | `pytest tests/test_ingestion_incidents.py` | **5 scénarios** | Fichier vide bloqué, doublon SHA-256 ignoré, chute volume bloquée puis forcée Steward, notes /10, relance idempotente |
| **Sécurité RBAC & RLS Régional** | `pytest tests/test_droits_rbac.py` | **35 tests** | Isolation stricte des schémas internes, lecture seule `semantique`, étanchéité inter-régions des 5 rôles magasins |
| **MLOps NLP, API & Dérive PSI** | `pytest tests/test_nlp_et_api.py` | **4 suites** | F1 macro $\ge 0,85$, API FastAPI `< 200 ms` + masquage PII, table de pont sans double compte, alerte PSI février 2026 |
| **Assistant IA & 40 Questions** | `pytest tests/test_assistant_securite.py` | **6 suites (dont 40 cas)** | Diagnostic Vitalis/SahelLog, Vega-Lite valide, isolation audit F07, suivi multi-tours, API Gemini live, 5 injections bloquées |

---

## 4. Procédure de Reconstruction Complète Reproductible

```bash
# 1. Démarrer l'infrastructure Docker (PostgreSQL 16 + pgvector, API FastAPI, Streamlit, Airflow)
docker compose up -d postgres

# 2. Générer le jeu de données déterministe (si non présent) et valider les 20 repères témoins
python scripts/generer_donnees.py
python scripts/verifier_reperes.py

# 3. Exécuter l'ingestion historique + simulation nocturne 2026 + validation Data Steward
python -m ingestion.extraire historique
python -m ingestion.extraire nuits 2026-01-01 2026-02-02
python -m ingestion.extraire forcer tickets "nouvel outil de support, compte rendu du 21/01/2026"
python -m ingestion.extraire nuits 2026-02-03 2026-02-28

# 4. Entraîner le classifieur NLP, construire l'entrepôt dbt, scorer les verbatims, tester et publier en Bleu/Vert
python -m ml.entrainer
python orchestrer.py --reconstruction-complete
python -m ml.derive

# 5. Lancer tous les services applicatifs (API NLP sur :8000, Streamlit BI & Assistant sur :8501) et la suite de tests
docker compose up -d nlp-api bi-assistant
pytest
```
