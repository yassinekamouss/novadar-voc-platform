# Dossier d'Architecture Technique et Décisionnelle (Lots 3, 5 & 7)

**Projet** : Plateforme Décisionnelle & Assistant BI Conversationnel « Voix du Client » — **NovaDar**

---

## 1. Vue d'Ensemble : Architecture de Référence en 7 Couches

La plateforme implémente l'architecture décisionnelle intelligente de référence (chapitre 0, figure 0.4 du cours) articulée autour d'**un moteur PostgreSQL 16 (`pgvector`) unifié**, orchestré par **Docker Compose**, **dbt Core**, **Apache Airflow** (et son équivalent transactionnel `orchestrer.py`), **MLflow / FastAPI** et **Streamlit + Gemini Interactions API**.

```mermaid
flowchart TB
    subgraph L1["Couche 1 — Sources Opérationnelles Hétérogènes"]
        ERP["ERP Ventes & Retours (CSV FR / ISO)"]
        LOG["Événements Transporteurs (JSONL)"]
        VOC["Avis Site & EchoAvis (JSONL) / NPS / Tickets SAV"]
        CRM["CRM Clients & Segments / Référentiels / 11 Docs Markdown"]
    end

    subgraph L2["Couche 2 — Ingestion Contrôlée & Zone Bronze"]
        EXT["ingestion/extraire.py : SHA-256, Schéma, Fichier vide, Volume < 50% moy. 30j"]
        BRZ["Archive Bronze immuable (Parquet partitionné par date) + Schéma PostgreSQL raw.*"]
    end

    subgraph L3["Couche 3 — Transformation ELT & Entrepôt Kimball (dbt Core)"]
        ARG["Schéma argent : Typage, Mapping anciens SKU, MDM Clients, Conversion notes /5, Masquage PII regex, Tables anomalies_*"]
        OR["Schéma or (Constellation) : 9 Dimensions (2 SCD2 à clés stables), 7 Tables de faits, Table de pont pondérée pont_verbatim_theme"]
    end

    subgraph L4["Couche 4 — Couche Sémantique Fermée & Cubes OLAP"]
        SEM["Schéma semantique (v_*) : Définition unique des 8 KPI, hiérarchies conformes, sécurité RBAC/RLS par région"]
    end

    subgraph L5["Couche 5 — Intelligence Textuelle & MLOps"]
        ML["Classifieur Multi-label Calibré (MLflow Registry) + API FastAPI (< 200 ms) + Surveillance de dérive PSI"]
        RAG["Index Hybride (BM25 + pgvector / TF-IDF char) sur verbatims masqués & documents filtrés par rôle"]
    end

    subgraph L6["Couche 6 — Assistant BI Conversationnel & Agent Supervisé"]
        CMP["Interpréteur Gemini -> Schéma JSON Pydantic -> Compilateur SQL lecture seule (Zéro SQL par le LLM)"]
        AGT["Boucle ReAct (<= 8 étapes, 6 outils) + Générateur Vega-Lite/Plotly + Contrôleur automatique des nombres & citations"]
    end

    subgraph L7["Couche 7 — Restitution Unifiée & Boucle de Pilotage (Streamlit)"]
        UI["Tableaux de bord Stratégique (BSC), Tactique, Opérationnel + Interface Assistant avec Validation Humaine"]
    end

    L1 --> EXT --> BRZ --> ARG --> OR --> SEM
    OR <--> ML
    OR --> RAG
    CRM --> RAG
    SEM --> UI
    SEM --> CMP --> AGT --> UI
    RAG --> AGT
```

### Correspondance avec les 5 Couches BI Classiques (Lot 5.2)
1. **Sources** : Fichiers plats ERP, CRM, Helpdesk, Transporteurs, Plateformes d'avis et Corpus documentaire Markdown.
2. **Intégration (ETL/ELT & Zone de transit)** : `ingestion/extraire.py`, zone Bronze Parquet datée, tables `raw.*` et journalisation `audit.*`.
3. **Entrepôt de données (Data Warehouse)** : Couches `argent` (normalisation, qualité, MDM, anonymisation) et `or` (constellation Kimball historisée en SCD 2).
4. **Modèle analytique & Couche sémantique** : Schéma `semantique` (`v_*`) centralisant les formules des ratios/NPS, les hiérarchies et le filtrage de sécurité régional, complété par le catalogue de cubes OLAP (`bi/olap/`).
5. **Restitution & Décision** : Application multi-niveaux **Streamlit** (`bi/app.py`) unifiant les 3 tableaux de bord de pilotage et l'assistant conversationnel supervisé.

---

## 2. Justification des Choix Technologiques Clés

| Composant | Choix retenu | Alternative écartée | Justification d'ingénierie |
|---|---|---|---|
| **Moteur de données unifié** | **PostgreSQL 16 (`pgvector/pgvector:pg16`)** | Bases séparées (SQL + NoSQL + Vector DB dédiée) | Un seul moteur transactionnel ACID héberge l'entrepôt relationnel, l'index RAG, le journal d'audit et un unique système de droits RBAC/RLS SQL. |
| **Transformation ELT** | **dbt Core (`dbt-postgres`)** | Scripts Python/Pandas ad-hoc | Lignage déclaratif automatique, tests génériques et singuliers intégrés au pipeline, gestion propre des environnements de pré-publication (`*_build`). |
| **Restitution BI & Sécurité** | **Streamlit + Plotly/Altair + RBAC PostgreSQL** | Power BI Desktop (`.pbix`) | Portabilité totale multi-OS sous Docker Compose, versionnement Git 100 % texte (code-as-BI), intégration native dans la même interface que l'agent conversationnel, et sécurité par région appliquée **dans PostgreSQL** (impossible à contourner côté client). |
| **Classifieur de verbatims** | **TF-IDF hybride (mots 1–2g + caractères 3–5g) + Régression Logistique Calibrée + Seuils par thème** | Fine-tuning LLM lourd sur CPU | F1 macro > 0,90 sur les 9 thèmes (y compris thèmes rares), latence d'inférence < 15 ms par lot (bien sous la limite de 200 ms), explicabilité directe par coefficients des termes contributifs. |
| **LLM de l'Assistant** | **Gemini (`gemini-3.5-flash-lite` via Interactions API) + Planificateur Déterministe de secours** | Ollama local 8B (16 Go RAM requis) | Zéro empreinte mémoire locale, latence faible, conformité stricte **Loi 09-08** garantie par architecture (seuls le catalogue de métadonnées, des agrégats anonymes et des extraits pré-masqués `[TÉLÉPHONE]`/`[COURRIEL]` transitent vers l'API), et résilience hors-ligne grâce au mode déterministe. |

---

## 3. Mécanisme de Publication Atomique « Bleu / Vert »

Pour garantir qu'aucun décideur ni agent IA ne lise jamais un entrepôt partiellement reconstruit ou contenant une anomalie de données :

1. **Préparation (`preparer_construction`)** : Création de schémas temporaires `argent_build`, `or_build`, `semantique_build` (avec copie des tables persistantes `or.fait_theme_verbatim`). Pendant toute la durée du calcul, les utilisateurs lisent `semantique` sans interruption ni verrou.
2. **Construction & Validation (`dbt seed`, `dbt run`, `dbt test`)** : Exécution intégrale dirigée vers les schémas `*_build` via la variable `VOC_SUFFIXE_SCHEMA=_build`.
3. **Bascule Transactionnelle (`publier`)** : Si et seulement si **100 % des tests dbt réussissent**, une **unique transaction SQL** renomme `argent/or/semantique` en `*_old` puis `*_build` en `argent/or/semantique`, rétablit les privilèges `GRANT` et inscrit l'événement dans `audit.publication`. En cas d'échec d'un seul test, la publication est refusée (`statut = 'refusee'`), une alerte critique est émise et la version précédente demeure intacte.

---

## 4. Flux Sécurisé d'une Question Posée à l'Assistant (Lot 7)

```mermaid
sequenceDiagram
    actor U as Décideur (Rôle & Région)
    participant ST as Interface Streamlit
    participant LLM as Gemini Interactions API
    participant CMP as Compilateur Pydantic / SQL
    participant PG as PostgreSQL (semantique & rag)
    participant CTL as Contrôleur Automatique

    U->>ST: Pose une question en langage naturel
    ST->>ST: Vérifie le rôle RBAC & détecte demandes PII interdites
    ST->>LLM: Envoie question + catalogue fermé des mesures/axes (Zéro PII)
    LLM-->>ST: Retourne JSON structuré (RequeteSemantique / Plan d'outils)
    ST->>CMP: Valide via schéma Pydantic strict
    CMP->>PG: Exécute SQL compilé en lecture seule + RAG filtré par rôle AVANT classement
    PG-->>CMP: Retourne agrégats certifiés + verbatims masqués (injections neutralisées)
    CMP->>ST: Génère spécification graphique validée (règles métier)
    CMP->>LLM: Demande synthèse à partir des seules observations d'outils
    LLM-->>CTL: Brouillon de synthèse sourcée
    CTL->>CTL: Vérifie chaque nombre contre les outils, les citations et les droits du rôle
    CTL-->>ST: Affiche Graphique + Décomposition + Synthèse (Statut : À valider)
    U->>ST: Validation ou rejet humain -> Journalisé dans audit.journal_agent
```
