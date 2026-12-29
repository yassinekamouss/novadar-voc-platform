# Catalogue des Cubes et d'Analyses OLAP (Lot 4)

**Projet** : Plateforme Décisionnelle & Assistant BI Conversationnel « Voix du Client » — **NovaDar**  
**Architecture OLAP retenue** : **ROLAP hybride sur PostgreSQL 16** (schéma en constellation `or`, couche sémantique unifiée `semantique.v_*` et table agrégée matérialisée `or.fait_satisfaction_produit_mois`).

---

## 1. Justification de l'Architecture ROLAP sur PostgreSQL 16

| Critère | ROLAP PostgreSQL 16 (Retenu) | MOLAP propriétaire (Import `.pbix`) |
|---|---|---|
| **Gouvernance & Source unique** | Les tableaux de bord Streamlit, les scripts OLAP et l'Agent IA interrogent exactement les **mêmes vues SQL** (`semantique.v_*`). | Risque de divergence entre formules DAX locales au fichier `.pbix` et requêtes Python de l'assistant. |
| **Sécurité par région (RLS)** | Filtrage `security_barrier` appliqué **dans le moteur de base de données** selon `current_user`. | Dépend de la couche cliente ; non réutilisable par l'API de l'assistant IA. |
| **Volumétrie & Latence** | ~308 000 lignes de ventes indexées + agrégat mensuel `fait_satisfaction_produit_mois` : temps de réponse `< 50 ms`. | Surdimensionné et restreint à Windows Desktop. |

---

## 2. Définition Formelle des 3 Cubes Décisionnels

### Cube 1 — Ventes et Retours (`semantique.v_ventes_retours` & `v_retours_motifs`)
* **Dimensions & Hiérarchies** :
  * `Temps` : `jour → annee_mois → trimestre → semestre → annee` (et `debut_semaine_iso`).
  * `Produit (SCD 2)` : `sku (libelle) → sous_categorie → categorie` ; axe `code_fournisseur` historisé à la date de vente.
  * `Géographie` : `ville → region`.
  * `Canal` : `web`, `appli`, `magasin`.
  * `Client (SCD 2)` : `segment_fidelite` (`Standard`, `Argent`, `Or`).
  * `Motif de retour` : `DEF`, `NCD`, `ABI`, `RET`, `ERR`.
* **Mesures & Règles d'agrégation** :
  * `unites_vendues`, `unites_retournees`, `unites_retournees_defaut`, `montant_net_dh`, `montant_rembourse_dh` : **Somme (`SUM`)**.
  * `nb_commandes` : **Compte distinct (`COUNT(DISTINCT id_commande)`)**.
  * `taux_retour_pct` : **Ratio calculé après agrégation** $= 100 \times \frac{\sum \text{unites\_retournees}}{\sum \text{unites\_vendues}}$.

### Cube 2 — Livraison (`semantique.v_livraisons`)
* **Dimensions** : `Temps` (date de commande), `Transporteur` (`RapidColis`, `AtlasExpress`, `SahelLog`), `Géographie` (`ville → region`), `Canal` (`web`, `appli`).
* **Mesures & Règles d'agrégation** :
  * `colis_livres`, `colis_a_temps`, `colis_endommages`, `nb_echecs_livraison` : **Somme (`SUM`)**.
  * `taux_livraison_a_temps_pct` (OTD) : **Ratio post-agrégation** $= 100 \times \frac{\sum \text{colis\_a\_temps}}{\sum \text{colis\_livres}}$.
  * `taux_colis_endommages_pct` : **Ratio post-agrégation** $= 100 \times \frac{\sum \text{colis\_endommages}}{\sum \text{colis\_livres}}$.

### Cube 3 — Satisfaction & Voix du Client (`v_avis`, `v_themes_avis`, `v_nps`, `v_tickets`, `v_pression_sav`)
* **Dimensions** : `Temps`, `Produit (SCD 2)`, `Géographie`, `Canal`, `Client (SCD 2)`, `Source avis` (`site`, `EchoAvis`), `Thème` (`code_theme → famille_theme`, via **table de pont pondérée** `pont_verbatim_theme`), `Catégorie ticket` (`LIV`, `PRD`, `FAC`, `RMB`, `AUT`).
* **Mesures & Règles d'agrégation** :
  * `nb_avis`, `est_avis_negatif`, `poids_avis_negatif` ($\sum \frac{\text{negatif}}{K_i}$), `nb_reponses`, `est_promoteur`, `est_detracteur`, `nb_tickets` : **Somme (`SUM`)**.
  * `note_moyenne_sur_5` : **Ratio post-agrégation** $= \frac{\sum \text{note\_sur\_5}}{\sum \text{nb\_avis}}$.
  * `nps` : **Différence de ratios post-agrégation** $= 100 \times \frac{\sum \text{est\_promoteur} - \sum \text{est\_detracteur}}{\sum \text{nb\_reponses}}$.
  * `delai_median_heures` : **Quantile (`PERCENTILE_CONT(0.5)`)**.

---

## 3. Raisonnement Diagnostique Chaîné en 6 Opérations OLAP

Chaque opération répond à la question soulevée par l'étape précédente (scripts exécutables dans `bi/olap/`) :

1. **Opération 1 — Roll-up enseigne (`a01_rollup_drilldown_categorie.sql`)** : Le taux de retour global grimpe de **5,2 %** (2024 : 4 828 / 92 166) à **6,8 %** (2025 : 6 915 / 102 195), soit **+1,6 pt (+2 087 unités)**. *Où cette hausse se concentre-t-elle ?*
2. **Opération 2 — Drill-down par catégorie (`a01_rollup_drilldown_categorie.sql`)** : Seul le **Petit électroménager** décroche brutalement, passant de **4,6 %** à **8,6 % (+4,0 pts)**, tandis que les 4 autres catégories restent stables (+0,0 à +0,7 pt). *Quels produits tirent cette catégorie vers le haut ?*
3. **Opération 3 — Drill-down par produit & classement `RANK` (`a02_drilldown_rang_produits.sql`)** : Parmi les références à ≥ 200 ventes, les 3 premières places appartiennent toutes à la **gamme Vitalis** : *Blender Vitalis 800 Pro* (**21,4 %** annuel, **22,9 %** depuis mars), *Blender Vitalis 600* (**21,3 %** / **22,9 %**) et *Hachoir Vitalis 300* (**11,2 %** / **12,3 %**). Hors Vitalis, le Petit électroménager reste à **4,9 %**. *Quel facteur industriel explique cette anomalie ?*
4. **Opération 4 — Dice sur la version du fournisseur SCD 2 (`a03_dice_scd2_fournisseur.sql`)** : Le fournisseur **`F07`** affiche **20,9 %** de retours en 2025 (**1 670 / 7 993**), contre **5,0 % à 6,2 %** pour tous les autres fournisseurs (`F01` à `F06`, y compris `F03` à **6,0 %**). *Quand la rupture s'est-elle produite et pour quel motif ?*
5. **Opération 5 — Pivot Motif × Mois (`a04_pivot_motif_mois.sql`)** : Sur le Petit électroménager, le motif **Défectueux (`DEF`)** quadruple dès **mars 2025** (de 32 en janvier et 40 en février à **157 en mars**, jusqu'à **221 en novembre**), faisant bondir le taux mensuel de **4,1 % à 9,0 %** pile à la date de bascule F03 → F07 (`01/03/2025`). *Quelle est la population exacte concernée par un rappel ?*
6. **Opération 6 — Drill-through unitaire (`a05_drillthrough_rappel_vitalis_f07.sql`)** : Sur les **9 377 unités** Vitalis F07 vendues jusqu'à fin février 2026, **1 888** ont déjà été retournées (dont **1 603 pour défaut `DEF`**) et **7 489 unités actives** demeurent chez les clients (**2 032** Blenders 600, **3 319** Blenders 800 Pro, **2 138** Hachoirs 300).

### Second Diagnostic par Drill-Across : Livraison × Satisfaction (`a06_drillacross_livraison_nps.sql`)
En croisant `v_livraisons` et `v_nps` sur leurs dimensions conformes (`Transporteur`, `Région`, `Semestre`) au S2 2025 :
* **SahelLog** (introduit le `01/07/2025` dans le Sud) plafonne à **70,9 %** de livraisons à temps (contre **91,1 %** au S2 2024 et un seuil contractuel de **90 %**), avec **4,7 %** de colis endommagés (contre **0,9 %** chez RapidColis et **1,2 %** chez AtlasExpress).
* Le NPS des commandes livrées par SahelLog tombe à **10,5**, entraînant le NPS global de la région **Sud** de **32,6** (2024) à **21,2** (2025). Parallèlement, les commandes comportant un produit **Vitalis F07** affichent un NPS de **17,5** contre **38,7** pour le reste des commandes.

---

## 4. Catalogue Récapitulatif des 12 Analyses SQL (`bi/olap/`)

| Fichier SQL | Opérateur SQL / OLAP mobilisé | Question de la matrice couverte | Résultat clé vérifié |
|---|---|---|---|
| `a01_rollup_drilldown_categorie.sql` | `GROUP BY ROLLUP`, `GROUPING()` | Q01 — Évolution enseigne & catégories | Global `5,2 % → 6,8 %` ; PEM `4,6 % → 8,6 %` |
| `a02_drilldown_rang_produits.sql` | `RANK() OVER (...)`, `HAVING >= 200` | Q02 — Classement produits critiques | Top 3 = Vitalis (`21,4 %`, `21,3 %`, `11,2 %` ; `22,9 %` dès mars) |
| `a03_dice_scd2_fournisseur.sql` | Jointure temporelle **SCD Type 2** | Q03 — Taux de retour par fournisseur actif | `F07` = `20,9 %` (`1 670 / 7 993`) vs `F03` = `6,0 %` |
| `a04_pivot_motif_mois.sql` | Pivot conditionnel `FILTER` + `LAG()` | Q04 — Dynamique mensuelle par motif | `DEF` passe de `40` (fév.) à `157` (mars) ; PEM `4,1 % → 9,0 %` |
| `a05_drillthrough_rappel_vitalis_f07.sql` | Drill-through & `ROLLUP(sku)` | Q05 — Dimensionnement lot rappel F07 | `1 603` retours DEF ; `7 489` unités actives (`5 351` blenders) |
| `a06_drillacross_livraison_nps.sql` | **Drill-across** multi-faits par CTE | Q08 — Impact transporteur Sud sur NPS | SahelLog OTD `70,9 %`, casse `4,7 %`, NPS `10,5` ; Sud `21,2` |
| `a07_cube_nps_region_canal_fidelite.sql` | `GROUP BY CUBE(region, canal, segment)` | Q07 — NPS omnicanal × fidélité SCD 2 | Magasin `43,0` vs Sud livré `21,2` ; ventilation Standard/Argent/Or |
| `a08_grouping_sets_otd_logistique.sql` | `GROUP BY GROUPING SETS` | Q06 — Suivi SLA transporteurs × régions | Décrochage exclusif Sud S2 (`91,1 % → 70,9 %`) |
| `a09_lag_evolution_mensuelle_notes.sql` | `LAG()`, moyenne mobile `ROWS 2 PRECEDING` | Q09 — Tendance notes avis PEM (/5) | Chute PEM `3,78 → 3,56` ; Blender 600 tombe à `3,10 / 5` |
| `a10_pont_pondere_themes_avis_negatifs.sql` | **Table de pont pondérée** `SUM(poids)` | Q10 — Thèmes irritants sans double compte | Somme pondérée exacte (`QUAL_PANNE` #1, `LIV_RETARD` #2) |
| `a11_indicateur_avance_panne_4sem.sql` | Fenêtre glissante `3 PRECEDING` | Q11 — Alerte précoce pannes 4 semaines | Détection dès fin mars 2025 sur `PEM-BLD-600` et `PEM-BLD-800` |
| `a12_decomposition_ecart_retours.sql` | Décomposition Shift-Share Volume / Taux | Q13 — Part de responsabilité dans `+2 087` | Volume `+516` (`25 %`), Taux Vitalis `+1 280` (`61 %`), Autres `+291` (`14 %`) |

---

## 5. Équivalents Formels en DAX et en MDX (Exigence Lot 4.4)

### 5.1 Mesures DAX (Modèle Tabulaire / Couche Sémantique)

```dax
-- 1. Taux de retour cohorté à la date de vente (mesure non additive calculée après agrégation)
Taux de Retour (%) =
DIVIDE(
    CALCULATE(
        SUM(fait_retour[quantite_retournee]),
        USERELATIONSHIP(fait_retour[id_date_vente], dim_date[id_date])
    ),
    SUM(fait_vente[quantite_vendue]),
    0
) * 100

-- 2. Net Promoter Score (NPS) à partir de ses composantes additives 0/1
NPS =
VAR NbReponses = SUM(fait_reponse_nps[nb_reponses])
VAR Promoteurs = SUM(fait_reponse_nps[est_promoteur])
VAR Detracteurs = SUM(fait_reponse_nps[est_detracteur])
RETURN
    DIVIDE(Promoteurs - Detracteurs, NbReponses, BLANK()) * 100

-- 3. Avis négatifs pondérés par thème (exploitation de la table de pont N-N sans double comptage)
Avis Negatifs Ponderes =
SUMX(
    pont_verbatim_theme,
    pont_verbatim_theme[poids] * RELATED(fait_avis[est_avis_negatif])
)
```

### 5.2 Requêtes MDX Équivalentes (Analyses A01 et A06)

```mdx
-- Analyse MDX 1 : Taux de retour 2024 vs 2025 par hiérarchie Catégorie (Roll-up & Drill-down)
WITH
  MEMBER [Measures].[Taux Retour Pct] AS
    IIF([Measures].[Unites Vendues] = 0, NULL,
        ([Measures].[Unites Retournees] / [Measures].[Unites Vendues]) * 100),
    FORMAT_STRING = "0.0"
SELECT
  { ([Temps].[Annee].[2024], [Measures].[Taux Retour Pct]),
    ([Temps].[Annee].[2025], [Measures].[Taux Retour Pct]) } ON COLUMNS,
  { [Produit].[Hierarchie].[All],
    [Produit].[Hierarchie].[Categorie].MEMBERS } ON ROWS
FROM [Cube_Ventes_Retours];

-- Analyse MDX 2 : Drill-across Livraison à temps et NPS par Transporteur au S2 2025
WITH
  MEMBER [Measures].[OTD Pct] AS
    ([Measures].[Colis A Temps] / [Measures].[Colis Livres]) * 100, FORMAT_STRING = "0.0"
  MEMBER [Measures].[Score NPS] AS
    (([Measures].[Promoteurs] - [Measures].[Detracteurs]) / [Measures].[Reponses NPS]) * 100, FORMAT_STRING = "0.0"
SELECT
  { [Measures].[Colis Livres], [Measures].[OTD Pct], [Measures].[Score NPS] } ON COLUMNS,
  NON EMPTY [Transporteur].[Transporteur].MEMBERS ON ROWS
FROM [Cube_Virtuel_Livraison_Satisfaction]
WHERE ( [Temps].[Semestre].[2025-S2] );
```
