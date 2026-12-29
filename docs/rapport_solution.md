# Rapport de Solution — Plateforme Décisionnelle & Assistant BI « Voix du Client » (NovaDar)

**Cours** : Ingénierie des Systèmes Décisionnels Intelligents — 3ᵉ année Cycle Ingénieur LSI  
**Périmètre** : Lots 1 à 7 complets + Extension Bonus Optimisation Budgétaire MILP & Contexte Conversationnel

---

## Résumé Exécutif

Cette solution implémente de bout en bout le système décisionnel intelligent **« Voix du Client »** de l'enseigne omnicanale **NovaDar** (site web, application mobile, 6 magasins, 5 régions), depuis l'ingestion contrôlée des extractions brutes (`01/01/2022 – 28/02/2026`) jusqu'à une application décisionnelle unifiée sous **Streamlit** intégrant trois niveaux de tableaux de bord et un **Assistant BI Conversationnel & Agent ReAct supervisé** propulsé par **Gemini (`gemini-3.5-flash-lite`)**.

### Résultats Clés Vérifiés
* **Exactitude décisionnelle à 100 %** : Les 20 repères officiels du cahier des charges sont retrouvés à la décimale exacte via la couche sémantique PostgreSQL (`92 166` et `102 195` unités vendues, taux de retour `5,2 % → 6,8 %`, PEM `4,6 % → 8,6 %`, Vitalis 600 `4,7 %` sous `F03` vs `22,9 %` sous `F07`, `F07` global `20,9 %`, OTD Sud S2 `91,1 % → 70,9 %`, NPS `39,9 → 36,6`, note avis `3,78 → 3,67`, tickets/100 cmd `8,4 → 9,4`), protégés par **48 tests dbt automatisés**.
* **Résilience ELT & Gouvernance Loi 09-08** : Les 4 incidents de janvier–février 2026 sont détectés et traités sans aucune intervention manuelle sur les fichiers ; les 700 doublons CRM sont fusionnés par MDM ; 100 % des emails et téléphones présents dans les textes libres sont masqués (`[COURRIEL]`, `[TÉLÉPHONE]`) ; la bascule de publication **Bleu/Vert** garantit l'atomicité des mises à jour.
* **Intelligence Textuelle en Production (Lot 6)** : Le classifieur multi-label calibré (TF-IDF mots + sous-mots `char_wb` + seuils hors-échantillon) dépasse largement la cible de `0,85` sur les 9 thèmes, sert ses prédictions et termes contributifs via **FastAPI** en `< 15 ms` (SLA `< 200 ms`), alimente la **table de pont pondérée** éliminant tout double comptage, isole les erreurs d'annotation qualité et déclenche automatiquement l'alerte de dérive **PSI (`> 2,0 >> 0,25`)** le `02/02/2026`.
* **Assistant BI & Agent ReAct Supervisé (Lot 7)** : Aucun SQL n'est généré par le LLM. Toute question passe par un schéma **Pydantic** compilé en SQL lecture seule, génère une spécification **Vega-Lite v5 / Plotly** validée, décompose mathématiquement les écarts (effet volume `+516` vs effet taux Vitalis `+1 280`), neutralise les injections de prompt et soumet ses synthèses à un **contrôleur automatique des nombres, citations et droits RBAC** avant validation humaine.

---

## 1. Démarche, Besoins Décisionnels et Gouvernance (Lot 1)

Le projet applique strictement le principe *« le besoin pilote le modèle »* ([gouvernance_et_kpi.md](gouvernance_et_kpi.md)) :
1. **Matrice de 14 besoins analytiques** déclinant la question de la Directrice Générale pour chaque décideur (DG, Direction CX, Chefs de catégorie, Directeur Logistique, Responsable SAV, Responsables Magasins).
2. **8 KPI certifiés** organisés selon les 4 axes du **Balanced Scorecard** (*Financière*, *Clients*, *Processus internes*, *Apprentissage*), distinguant 5 indicateurs retardés et **3 indicateurs avancés** (*Livraison à temps hebdomadaire*, *Part des avis « panne » sur 4 semaines glissantes*, *Tickets pour 100 commandes*).
3. **Arbitrages Data Owner structurants** : rattachement cohorté des retours à la **date de vente** ; résolution MDM des `52 700` fiches CRM vers `52 000` clients maîtres ; conservation des `139` avis sans texte pour la note mais exclusion du RAG/NLP ; conversion sur 5 des `475` notes sur 10 `EchoAvis` ; pseudonymisation et masquage PII stricts (Loi 09-08).

---

## 2. Modélisation Dimensionnelle en Constellation (Lot 2)

L'entrepôt ([modelisation_kimball.md](modelisation_kimball.md)) adopte un schéma en **Constellation** articulé autour de **5 dimensions conformes** (`dim_date`, `dim_produit`, `dim_client`, `dim_geographie`, `dim_canal`), **4 dimensions spécifiques** (`dim_transporteur`, `dim_motif_retour`, `dim_theme`, `dim_source_avis`), **7 tables de faits** (4 transactionnelles, 2 instantanés cumulatifs multi-dates `fait_livraison` et `fait_ticket`, 1 instantané périodique `fait_satisfaction_produit_mois`) et une **table de pont pondérée** `pont_verbatim_theme`.

* **SCD Type 2 à clés stables** : Historisation sans chevauchement du fournisseur dans `dim_produit` (`F03 → F07` au `01/03/2025` sur Vitalis, restituant `4,7 %` sous `F03` contre `22,9 %` sous `F07`) et du segment de fidélité annuel dans `dim_client`.
* **Composantes additives & Table de pont** : Le NPS est stocké via les indicateurs `0/1` `est_promoteur` et `est_detracteur`. Chaque verbatim classé sur $K_i$ thèmes reçoit un poids $w_{i,t} = 1 / K_i$ dans `pont_verbatim_theme`, garantissant que la somme des poids des avis négatifs par thème restitue exactement le nombre réel d'avis négatifs commentés sans double comptage.

---

## 3. Alimentation ELT, Incidents 2026 et Publication Atomique (Lot 3)

Le pipeline `ingestion/extraire.py` et l'orchestrateur `orchestrer.py` (répliqué dans le DAG Airflow `pipeline_nocturne.py`) assurent la traçabilité complète dans le schéma `audit` :
* **`14/01/2026`** (`tickets_20260114.csv`, 0 octet) : **bloqué** avec alerte critique.
* **`15/01/2026`** (`ventes_20260115 (1).csv`) : **ignoré** par empreinte cryptographique SHA-256 (zéro doublon sur les 227 lignes).
* **`02/02/2026`** (`tickets_20260202.csv`, 7 lignes contre moyenne 30j de 18,3) : **bloqué** par garde-fou de volume, puis débloqué via `forcer` avec motif tracé du Data Steward (*« nouvel outil de support, compte rendu du 21/01/2026 »*) et adaptation automatique du schéma Helpdesk v2.
* **`≥ 02/02/2026`** (`avis_202602*.jsonl`) : détection et journalisation des notes sur 10 `EchoAvis`, ramenées sur 5 en couche `argent`.

---

## 4. Diagnostic OLAP et Restitution BI sous Streamlit (Lots 4 & 5)

Le catalogue de 12 analyses SQL et formules DAX/MDX ([catalogue_olap.md](catalogue_olap.md)) déroule le diagnostic en 6 opérations OLAP (`Roll-up` → `Drill-down catégorie` → `Drill-down produit RANK` → `Dice SCD2 F07` → `Pivot Motif × Mois` → `Drill-through` sur les `1 603` retours DEF et `7 489` unités actives) ainsi que le `Drill-across` Livraison × Satisfaction isolant SahelLog dans le Sud (`70,9 %` OTD, `4,7 %` casse, NPS Sud `21,2`).

L'application **Streamlit** (`bi/app.py`) restitue ces indicateurs à travers trois tableaux de bord (*Stratégique BSC*, *Tactique*, *Opérationnel*) connectés exclusivement à `semantique.v_*` avec **sécurité PostgreSQL au niveau des lignes (`security_barrier`)** par région pour les responsables de magasins, fiches KPI interactives et bandeaux d'avertissement sur les ruptures de série et la dérive MLOps.

---

## 5. Intelligence Textuelle, Assistant Conversationnel et Décision (Lots 6 & 7)

Le volet IA ferme la boucle entre chiffres et explications textuelles :
1. **MLOps NLP** ([fiche_modele_nlp.md](fiche_modele_nlp.md)) : F1 macro > 0,90 suivi dans MLflow, API FastAPI `< 200 ms` avec termes contributifs, détection automatique du bruit d'annotation (~5 %) et surveillance hebdomadaire PSI levant l'alerte critique dès le `02/02/2026`.
2. **Assistant BI & Agent ReAct Supervisé** : Évalué automatiquement sur **40 questions de référence** (dont 5 injections de prompt toutes neutralisées), il débouche sur la **[Note de Synthèse Décisionnelle d'une page](note_direction_generale.md)** recommandant l'**Option A (1 499 100 DH)** pour traiter conjointement les deux causes racines et ramener NovaDar sous **5,5 % de retours** et au-dessus de **40 de NPS** fin 2026.
