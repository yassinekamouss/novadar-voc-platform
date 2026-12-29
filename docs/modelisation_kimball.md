# Dossier d'Analyse et de Modélisation Dimensionnelle (Lot 2)

**Projet** : Plateforme Décisionnelle & Assistant BI Conversationnel « Voix du Client » — **NovaDar**  
**Méthodologie** : Cycle de vie dimensionnel de Ralph Kimball (4 étapes, architecture en **Constellation de faits**, dimensions conformes, SCD Type 2 à clés stables et table de pont pondérée).

---

## 1. Justification de l'Architecture en Constellation

Le système d'information de NovaDar couvre six processus opérationnels distincts qui ne partagent ni la même horloge (vente immédiate vs livraison multi-étapes vs enquête J+8 vs ticket SAV asynchrone), ni la même granularité (ligne d'article commandé vs colis global par commande vs verbatim multi-thèmes).

* **Rejet d'une table plate unique (OBT)** : Dupliquerait les montants de commande sur chaque retour, avis ou thème, rendant les sommes fausses sans `COUNT(DISTINCT)` coûteux et fragiles.
* **Rejet du schéma en flocon (Snowflake)** : Normaliser `sous_categorie → categorie` ou `ville → region` alourdirait les jointures OLAP et compliquerait le compilateur sémantique de l'assistant IA sans gain significatif d'espace (quelques centaines de lignes de dimensions).
* **Choix retenu — Schéma en Constellation ( Galaxie d'étoiles )** : **7 tables de faits** (plus une table de pont pondérée) regroupées en **3 magasins décisionnels (Data Marts)** — *Ventes & Retours*, *Livraison*, *Satisfaction & Voix du Client* — reliés par **5 dimensions conformes** dénormalisées (`dim_date`, `dim_produit`, `dim_client`, `dim_geographie`, `dim_canal`), permettant le **drill-across** sans aucun biais de cardinalité.

---

## 2. Fiches de Modélisation Kimball par Processus (Les 4 Étapes)

> **Règle absolue sur la typologie des mesures** : Aucun ratio (taux de retour, % OTD) ni score composite non additif (**NPS**, moyenne de notes) n'est stocké pré-agrégé. Seules leurs **composantes élémentaires additives** (`0/1`, quantités, montants, sommes de notes converties) sont matérialisées.

### Processus 1 — Ventes (`or.fait_vente`)
1. **Processus métier** : Enregistrement des achats clients sur le site web, l'application mobile et dans les 6 magasins physiques.
2. **Granularité** : **Une ligne par ligne d'article d'une commande client** `(id_commande, num_ligne)`.
3. **Dimensions valables à ce grain** : `dim_date` (date de commande), `dim_produit` (**version SCD 2 valide à la date de commande**), `dim_client` (**version SCD 2 valide à la date de commande**), `dim_geographie` (ville de livraison ou magasin), `dim_canal`, plus `id_commande` en **dimension dégénérée**.
4. **Mesures** :
   * `quantite_vendue` *(INT — **Additive**)*
   * `montant_brut_dh` $= \text{quantite} \times \text{prix\_unitaire}$ *(NUMERIC — **Additive**)*
   * `montant_remise_dh` *(NUMERIC — **Additive**)*
   * `montant_net_dh` $= \text{quantite} \times \text{prix\_unitaire} \times (1 - \text{remise}/100)$ *(NUMERIC — **Additive**)*
   * `prix_unitaire_dh`, `remise_pct` *(NUMERIC — **Non additives**, conservées uniquement pour le drill-through unitaire)*

### Processus 2 — Retours Produits (`or.fait_retour`)
1. **Processus métier** : Réception et remboursement des articles retournés par les clients dans le délai de garantie/retour.
2. **Granularité** : **Une ligne par déclaration de retour sur une ligne de commande** `(id_retour)`.
3. **Dimensions valables à ce grain** : `dim_date` selon **deux rôles** (`id_date_retour` et `id_date_vente`, héritée de la vente d'origine pour le calcul cohorté du KPI-01), `dim_produit` (**version SCD 2 en vigueur à la date de la vente initiale**), `dim_client` (SCD 2), `dim_geographie`, `dim_canal`, `dim_motif_retour`, plus `id_commande` et `num_ligne` (dimensions dégénérées).
4. **Mesures** :
   * `quantite_retournee` *(INT — **Additive**)*
   * `quantite_retournee_defaut` *(INT 0/quantité si `code_motif = 'DEF'` — **Additive**)*
   * `montant_rembourse_dh` *(NUMERIC — **Additive**)*
   * `delai_retour_jours` *(INT — **Non additive** telle quelle ; on stocke la valeur pour la médiane ou la somme avec compteur)*

### Processus 3 — Suivi Logistique des Colis (`or.fait_livraison`)
1. **Processus métier** : Cycle de vie d'acheminement d'une commande expédiée (hors retrait direct en magasin), de l'expédition à la remise effective au client.
2. **Granularité** : **Une ligne par commande expédiée** `(id_commande)` — table de faits de type **Instantané Cumulatif (*Accumulating Snapshot*)**.
3. **Dimensions valables à ce grain** : `dim_date` selon **quatre rôles** (`id_date_commande`, `id_date_expedition`, `id_date_promise`, `id_date_livraison`), `dim_transporteur`, `dim_geographie` (ville/région de livraison), `dim_client` (SCD 2), `dim_canal`, `id_commande` (dégénérée).
4. **Mesures** :
   * `nb_colis` $= 1$ *(INT — **Additive**)*
   * `est_livre` *(INT 0/1 — **Additive**)*
   * `est_livre_a_temps` *(INT 0/1 : $1$ si $\text{date\_livraison} \le \text{date\_promise}$ — **Additive**, numérateur de l'OTD)*
   * `est_endommage` *(INT 0/1 : $1$ si `etat_colis = 'endommage'` — **Additive**)*
   * `nb_echecs_livraison` *(INT — **Additive**)*
   * `delai_livraison_jours` *(INT — **Semi-additive / sommable avec `est_livre`** pour délai moyen)*

### Processus 4 — Avis Clients Produits (`or.fait_avis`)
1. **Processus métier** : Publication d'évaluations notées et commentées sur le site NovaDar ou la plateforme partenaire `EchoAvis`.
2. **Granularité** : **Une ligne par avis client unique dédoublonné** `(id_avis)`.
3. **Dimensions valables à ce grain** : `dim_date` (date de l'avis + `id_date_vente`), `dim_produit` (version SCD 2 de la commande liée), `dim_client` (SCD 2), `dim_geographie`, `dim_canal`, `dim_source_avis`, `id_commande` (dégénérée).
4. **Mesures** :
   * `nb_avis` $= 1$ *(INT — **Additive**, dénominateur de la note moyenne)*
   * `note_sur_5` $= \text{note\_brute} \times 5 / \text{echelle}$ *(NUMERIC(4,2) — **Additive en tant que somme des points**, jamais moyennée sur des sous-moyennes : $\overline{\text{Note}} = \sum \text{note\_sur\_5} \div \sum \text{nb\_avis}$)*
   * `est_avis_negatif` *(INT 0/1 si $\text{note\_sur\_5} \le 2$ — **Additive**)*
   * `est_avis_positif` *(INT 0/1 si $\text{note\_sur\_5} \ge 4$ — **Additive**)*
   * `a_texte` *(INT 0/1 — **Additive**)*

### Processus 5 — Enquêtes de Recommandation NPS (`or.fait_reponse_nps`)
1. **Processus métier** : Réponse client à l'enquête relationnelle envoyée 8 jours après l'achat/livraison.
2. **Granularité** : **Une ligne par réponse à l'enquête NPS** `(id_reponse)`.
3. **Dimensions valables à ce grain** : `dim_date` (`id_date_reponse` et `id_date_commande`), `dim_client` (SCD 2), `dim_geographie` (région livraison ou `Magasin`), `dim_canal`, `dim_transporteur` (`-1` si achat magasin), plus indicateur dégénéré `contient_vitalis_f07` et `id_commande`.
4. **Mesures** :
   * `nb_reponses` $= 1$ *(INT — **Additive**)*
   * `est_promoteur` *(INT 0/1 si $\text{score} \in \{9, 10\}$ — **Additive**)*
   * `est_passif` *(INT 0/1 si $\text{score} \in \{7, 8\}$ — **Additive**)*
   * `est_detracteur` *(INT 0/1 si $\text{score} \in [0..6]$ — **Additive**)*
   * `score_brut_0_10` *(INT — **Non additive** pour le NPS ! Stockée uniquement à titre descriptif ; $\text{NPS} = 100 \times \frac{\sum \text{est\_promoteur} - \sum \text{est\_detracteur}}{\sum \text{nb\_reponses}}$)*

### Processus 6 — Tickets du Service Client (`or.fait_ticket`)
1. **Processus métier** : Ouverture, traitement et clôture des demandes d'assistance SAV multi-canaux (téléphone, email, chat).
2. **Granularité** : **Une ligne par ticket du service client** `(id_ticket)` — **Instantané Cumulatif**.
3. **Dimensions valables à ce grain** : `dim_date` selon **deux rôles** (`id_date_ouverture`, `id_date_cloture`), `dim_client` (SCD 2), `dim_geographie`, `dim_canal` (canal de la commande liée), attributs dégénérés/conformes `canal_ticket`, `categorie_ticket` (5 codes harmonisés `LIV`, `PRD`, `FAC`, `RMB`, `AUT`), `priorite`, `outil_helpdesk` (`ancien_outil` vs `nouvel_outil_2026`).
4. **Mesures** :
   * `nb_tickets` $= 1$ *(INT — **Additive**)*
   * `est_cloture` *(INT 0/1 — **Additive**)*
   * `delai_resolution_heures` *(NUMERIC — **Non additive** pour la médiane ; utilisée avec `PERCENTILE_CONT(0.5)` ou sommée sur `est_cloture` pour la moyenne)*
   * `a_note_csat` *(INT 0/1 — **Additive**)*
   * `est_satisfait_csat` *(INT 0/1 si $\text{satisfaction} \in \{4, 5\}$ — **Additive**)*
   * `longueur_description_car` *(INT — utilisée pour la surveillance de dérive PSI)*

### Table Agrégée Périodique — Bilan Mensuel Produit (`or.fait_satisfaction_produit_mois`)
1. **Type** : **Instantané Périodique (*Periodic Snapshot*)** exigé par le cahier des charges (Lot 2.6).
2. **Granularité** : **Une ligne par version de produit (`id_produit`) et par mois calendaire (`annee_mois`)**.
3. **Dimensions** : `dim_produit` (SCD 2), `dim_date` (1ᵉʳ jour du mois).
4. **Mesures additives pré-agrégées** : `unites_vendues`, `montant_net_dh`, `unites_retournees`, `unites_retournees_defaut`, `montant_rembourse_dh`, `nb_avis`, `somme_notes_sur_5`, `nb_avis_negatifs`. *(Note : les mois sans vente ou sans avis pour un produit actif reçoivent `0`, garantissant la continuité des séries temporelles mensuelles).*

---

## 3. Matrice de Bus d'Entreprise (Enterprise Bus Matrix)

| Processus / Table de Faits | Type de Fait | `dim_date` | `dim_produit` (SCD 2) | `dim_client` (SCD 2) | `dim_geographie` | `dim_canal` | `dim_transporteur` | `dim_motif_retour` | `dim_source_avis` | `dim_theme` (via Pont) |
|---|---|---|---|---|---|---|---|---|---|---|
| `fait_vente` | Transactionnelle | **X** (vente) | **X** | **X** | **X** | **X** | — | — | — | — |
| `fait_retour` | Transactionnelle | **X** (vente, retour) | **X** | **X** | **X** | **X** | — | **X** | — | — |
| `fait_livraison` | Instantané cumulatif | **X** (4 rôles) | — | **X** | **X** | **X** | **X** | — | — | — |
| `fait_avis` | Transactionnelle | **X** (avis, vente) | **X** | **X** | **X** | **X** | — | — | **X** | **X** (`pont`) |
| `fait_reponse_nps` | Transactionnelle | **X** (réponse, vente) | — | **X** | **X** | **X** | **X** | — | — | **X** (`pont`) |
| `fait_ticket` | Instantané cumulatif | **X** (ouv., clôt.) | — | **X** | **X** | **X** | — | — | — | **X** (`pont`) |
| `fait_satisfaction_produit_mois` | Instantané périodique | **X** (mois) | **X** | — | — | — | — | — | — | — |

---

## 4. Conception des Dimensions, Hiérarchies et SCD Type 2 à Clés Stables

Toutes les dimensions possèdent un **membre « Inconnu / Non applicable » de clé `-1`** pour garantir l'intégrité référentielle sans perte de lignes lors des jointures internes OLAP.

### 4.1 Hiérarchies Analytiques
* **`dim_date`** (clé entière `id_date = AAAAMMJJ`, ex. `20250301`) :
  * *Hiérarchie calendaire* : `date_jour → annee_mois → trimestre → semestre → annee`
  * *Hiérarchie hebdomadaire indépendante* : `date_jour → debut_semaine_iso → annee_iso` *(une semaine chevauchant deux mois n'est jamais imbriquée sous le mois !)*
* **`dim_produit`** : `libelle (sku) → sous_categorie → categorie` (et axe `marque`, axe `code_fournisseur → raison_sociale`).
* **`dim_geographie`** : `ville → region` (avec attribut booléen `a_magasin_physique` ; membre spécial `'Magasin'` / région du magasin pour les achats en point de vente).
* **`dim_theme`** : `code_theme (libelle) → famille_theme` (`QUAL`, `CONF`, `LIV`, `SAV`, `PRIX`, `POS`).

### 4.2 Historisation SCD Type 2 à Clés de Substitution Déterministes Stables

> **Pourquoi pas un `ROW_NUMBER()` séquentiel ?**  
> Dans un entrepôt comportant des tables incrémentales (`MERGE`) ou alimentées par un microservice externe (`fait_theme_verbatim`), regénérer une dimension avec `ROW_NUMBER()` décale les clés lors de l'arrivée d'un nouveau produit ou client. Conformément au standard post-audit, nos clés de substitution SCD 2 sont **calculées de façon purement déterministe** à partir de la clé naturelle et de la date de début de validité (`ABS(HASHTEXT(cle_naturelle || '|' || date_debut))` modulo $2^{30}$, avec `-1` réservé à l'inconnu).

1. **`dim_produit` — SCD Type 2 sur `code_fournisseur`** (autres attributs comme `prix_catalogue` en SCD 1) :
   * Le `01/03/2025`, les trois références de la gamme **Vitalis** (`PEM-BLD-600`, `PEM-BLD-800`, `PEM-HAC-300`) changent de fournisseur (`F03` → `F07`).
   * `dim_produit` contient donc **deux lignes** pour chacun de ces 3 SKU :
     * Version 1 (`F03`) : `date_debut = 2022-01-01`, `date_fin = 2025-02-28`, `est_courant = FALSE`.
     * Version 2 (`F07`) : `date_debut = 2025-03-01`, `date_fin = NULL`, `est_courant = TRUE`.
   * *Règle de jointure temporelle* : Un blender acheté le `25/02/2025` et retourné le `12/03/2025` est rattaché à sa **date de vente (`25/02/2025`)**, donc à la version **`F03`**, évitant d'imputer à tort à `F07` les retours des ventes antérieures.

2. **`dim_client` — SCD Type 2 sur `segment_fidelite`** (`Standard`, `Argent`, `Or`) :
   * `crm/segments_fidelite.csv` recalcule le segment chaque `1ᵉʳ janvier` selon le CA de l'année écoulée.
   * Les périodes consécutives sans changement de segment sont fusionnées (technique des *îlots* / *gaps-and-islands*), produisant des intervalles `[date_debut, date_fin]` contigus et sans chevauchement, protégés par 3 tests dbt singuliers (`test_scd2_sans_chevauchement`, `test_scd2_une_version_courante`, `test_scd2_rattachement_vitalis`).

---

## 5. Table de Pont Pondérée : Relation Plusieurs-à-Plusieurs Verbatims ↔ Thèmes

Un même verbatim client évoque fréquemment plusieurs irritants (ex. `AV124163` : *« Le moteur s'est arrêté au bout de 4 jours. Temps d'attente au téléphone beaucoup trop long. »* → `QUAL_PANNE` + `SAV_REPONSE`).

### Structure de `or.pont_verbatim_theme`
Construite au-dessus de `or.fait_theme_verbatim` (alimentée par le classifieur calibré du Lot 6 pour la version courante du modèle) :

| Colonne | Type | Rôle |
|---|---|---|
| `id_verbatim` | `TEXT` | Identifiant de l'avis (`AV...`), du ticket (`TK...`) ou de la réponse NPS (`NPS...`) |
| `type_source` | `TEXT` | `'avis'`, `'ticket'` ou `'nps'` |
| `id_theme` | `INT` (FK `dim_theme`) | Clé du thème détecté |
| `code_theme` | `TEXT` | Code métier (`QUAL_PANNE`, `LIV_RETARD`, …) |
| `probabilite` | `REAL` | Probabilité calibrée prédite par le modèle |
| `nb_themes_verbatim` | `INT` | Nombre total $K_i \ge 1$ de thèmes attribués à ce verbatim |
| `poids` | `NUMERIC(6,4)` | Facteur de pondération $w_{i,t} = \frac{1}{K_i}$ tel que $\sum_{t=1}^{K_i} w_{i,t} = 1,0000$ |

### Preuve d'élimination du double comptage
* **Requête pondérée (allocation stricte)** : $\sum (\text{fait\_avis.est\_avis\_negatif} \times \text{pont.poids})$. La somme sur les 9 thèmes restitue **exactement le nombre total d'avis négatifs commentés** (ex. `1 847` avis négatifs en 2025, contre `2 220` en comptage naïf non pondéré).
* **Requête d'impact (*reach* / présence)** : $\sum \text{fait\_avis.est\_avis\_negatif}$ sans multiplier par `poids` (uniquement pour répondre à *« Quel % des avis négatifs mentionnent au moins une fois une panne ? »*, jamais pour sommer des parts à 100 %). Les deux mesures sont distinguées explicitement dans la couche sémantique.

---

## 6. Schéma Conceptuel de la Constellation (Mermaid)

```mermaid
erDiagram
    DIM_DATE ||--o{ FAIT_VENTE : "id_date_commande"
    DIM_PRODUIT ||--o{ FAIT_VENTE : "id_produit (SCD2)"
    DIM_CLIENT ||--o{ FAIT_VENTE : "id_client (SCD2)"
    DIM_GEOGRAPHIE ||--o{ FAIT_VENTE : "id_geographie"
    DIM_CANAL ||--o{ FAIT_VENTE : "id_canal"

    DIM_DATE ||--o{ FAIT_RETOUR : "id_date_vente & id_date_retour"
    DIM_PRODUIT ||--o{ FAIT_RETOUR : "id_produit (SCD2 vente)"
    DIM_MOTIF_RETOUR ||--o{ FAIT_RETOUR : "id_motif"
    DIM_GEOGRAPHIE ||--o{ FAIT_RETOUR : "id_geographie"

    DIM_DATE ||--o{ FAIT_LIVRAISON : "4 roles de date"
    DIM_TRANSPORTEUR ||--o{ FAIT_LIVRAISON : "id_transporteur"
    DIM_GEOGRAPHIE ||--o{ FAIT_LIVRAISON : "id_geographie"

    DIM_PRODUIT ||--o{ FAIT_AVIS : "id_produit (SCD2)"
    DIM_SOURCE_AVIS ||--o{ FAIT_AVIS : "id_source_avis"
    FAIT_AVIS ||--o{ PONT_VERBATIM_THEME : "id_avis"
    FAIT_TICKET ||--o{ PONT_VERBATIM_THEME : "id_ticket"
    FAIT_REPONSE_NPS ||--o{ PONT_VERBATIM_THEME : "id_reponse"
    DIM_THEME ||--o{ PONT_VERBATIM_THEME : "id_theme (poids 1/K)"

    DIM_CLIENT ||--o{ FAIT_REPONSE_NPS : "id_client (SCD2)"
    DIM_GEOGRAPHIE ||--o{ FAIT_REPONSE_NPS : "id_geographie"
    DIM_TRANSPORTEUR ||--o{ FAIT_REPONSE_NPS : "id_transporteur"

    DIM_DATE ||--o{ FAIT_TICKET : "ouverture & cloture"
    DIM_CLIENT ||--o{ FAIT_TICKET : "id_client (SCD2)"

    DIM_PRODUIT ||--o{ FAIT_SATISFACTION_PRODUIT_MOIS : "id_produit (SCD2)"
    DIM_DATE ||--o{ FAIT_SATISFACTION_PRODUIT_MOIS : "id_date_mois"
```

---

## 7. Modèle Physique PostgreSQL et Stratégie d'Indexation

1. **Séparation en 3 schémas dbt avec bascule atomique Bleu/Vert** :
   * `argent` (`TABLE`) : `stg_ventes`, `stg_retours`, `stg_livraisons`, `stg_avis`, `stg_nps`, `stg_tickets`, `stg_clients`, `stg_segments_fidelite`, `stg_ref_*`, ainsi que `anomalies_clients_doublons`, `anomalies_avis`, `anomalies_retours`.
   * `or` (`TABLE` / `INCREMENTAL MERGE`) : les 9 tables `dim_*`, les 7 tables `fait_*`, `fait_theme_verbatim` et `pont_verbatim_theme`, avec clés primaires physiques posées par `post_hook` et index B-Tree sur les clés étrangères de jointure fréquente (`id_date_vente`, `id_produit`, `id_geographie`, `id_commande`).
   * `semantique` (`VIEW` + vues agrégées) : seule couche exposée aux rôles `bi_lecteur`, `assistant_lecteur` et `resp_<region>`, garantissant **une définition, un calcul, une source**.
