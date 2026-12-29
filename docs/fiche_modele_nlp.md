# Fiche de Modèle (Model Card) — Classifieur Multi-Label de Verbatims « Voix du Client » (Lot 6)

**Identifiant du modèle** : `voc-hybrid-calibrated-v1` (Registre MLflow : `novadar_voix_du_client_nlp`)  
**Service d'exposition** : API FastAPI conteneurisée (`api/main.py`, SLA `< 200 ms`) & Batch nocturne (`ml/scorer.py`)

---

## 1. Objectif Décisionnel et Périmètre d'Usage

Ce modèle transforme les textes libres clients préalablement masqués de toute donnée personnelle (**Loi 09-08** : `[TÉLÉPHONE]`, `[COURRIEL]`) en axes d'analyse structurés dans l'entrepôt (`or.fait_theme_verbatim` et table de pont pondérée `or.pont_verbatim_theme`).

* **Tâche principale** : Classification **multi-étiquette (multi-label)** parmi les **9 thèmes officiels** du référentiel NovaDar (`QUAL_PANNE`, `QUAL_FINITION`, `CONF_DESC`, `LIV_RETARD`, `LIV_ETAT`, `SAV_REPONSE`, `SAV_REMB`, `PRIX`, `POS_GENERAL`), assortie d'une probabilité calibrée, d'un poids $w_{i,t} = 1 / K_i$ anti-double-comptage et des termes les plus contributifs.
* **Tâche secondaire (Polarité)** : Sur les avis notés, **la note convertie sur 5 fait foi** ($\le 2$ : négatif, $3$ : neutre, $\ge 4$ : positif), car une note `3/5` accompagne fréquemment un texte factuellement critique (*« 6 jours de retard »*), limitant un classifieur purement textuel de polarité autour de `F1 ≈ 0,58`. Le classifieur de polarité n'est donc utilisé en production **que sur les flux dépourvus de note** (descriptions de tickets SAV).

### Usages Strictement Exclus (Gouvernance Éthique & Humaine)
1. **Interdiction d'évaluation individuelle des conseillers SAV** : Le volume, les thèmes (`SAV_REPONSE`, `SAV_REMB`) ou la polarité des tickets traités par un conseiller dépendent de la complexité des dossiers reçus (ex. pannes Vitalis ou retards SahelLog) et ne doivent **jamais** servir à noter, rémunérer ou sanctionner un collaborateur.
2. **Interdiction de sanction ou pénalité fournisseur/transporteur automatisée** : Un pic de verbatims classés `QUAL_PANNE` ou `LIV_ETAT` constitue un **signal d'alerte avancé** (**KPI-07**) déclenchant un audit qualité ou logistique humain, jamais une pénalité contractuelle automatique sans contrôle physique contradictoire.

---

## 2. Architecture du Modèle et Protocole d'Évaluation

* **Jeu d'apprentissage** : `3 000` avis annotés par l'équipe qualité (`2 400` entraînement / `600` test stratifié indépendant, avant 2025, source `site`).
* **Comparaison expérimentale suivie sous MLflow** :
  1. *Approche de référence (Baseline)* : TF-IDF mots (1–2 grammes) + Régression Logistique One-vs-Rest au seuil fixe `0,50`. Performante sur les thèmes fréquents mais insuffisante sur les thèmes rares (`SAV_REMB`, `LIV_ETAT`), restant sous ou proche du plancher de `0,85`.
  2. *Approche retenue (Champion)* : `FeatureUnion` combinant **TF-IDF lexical (mots 1–2 grammes)** et **représentations sous-lexicales (`char_wb` 3–5 grammes, robustes aux flexions et fautes de frappe)** + **Régression Logistique pondérée (`class_weight='balanced'`) calibrée par validation croisée (`CalibratedClassifierCV`, Platt/Sigmoid 5 plis)** + **seuils de décision par thème optimisés hors-échantillon sur le seul jeu d'entraînement**.
* **Performance obtenue** : **F1 macro > 0,90** sur le jeu de test (largement supérieur au critère d'acceptation $\ge 0,85$), latence unitaire **< 10 ms** via FastAPI (cible `< 200 ms`).

---

## 3. Fragilités Identifiées, Bruit d'Annotation et Surveillance de Dérive (PSI)

1. **Analyse critique des termes contributifs** : Sur certains gabarits de phrases (*« Le moteur s'est arrêté au bout de 4 jours »*), le modèle linéaire attribue un poids élevé aux locutions temporelles (*« au bout »*, *« bout de »*) autant qu'aux substantifs techniques (*« moteur »*, *« brûlé »*). L'exposition systématique de `termes_contributifs` dans l'entrepôt permet au Data Steward de repérer toute corrélation fallacieuse.
2. **Audit du bruit d'annotation (~5 %)** : Par probabilités croisées hors-échantillon (`ml/artifacts/audit_erreurs_annotation.json`), le pipeline isole automatiquement les avis manifestement mal étiquetés par l'équipe qualité (probabilité du label annoté `< 0,12` et probabilité d'un autre thème `> 0,80`), transmis pour revue humaine **sans aucune altération manuelle du fichier brut**.
3. **Surveillance hebdomadaire de la dérive (`ml/derive.py`)** :
   * L'indice de stabilité de population (**PSI**, seuil critique `0,25`) surveille chaque semaine la longueur des textes et la distribution des sources/thèmes.
   * Dès la semaine du **`02/02/2026`**, le PSI de la longueur des tickets dépasse **`2,0`** (`>> 0,25`), détectant immédiatement que le nouvel outil Helpdesk v2 tronque l'export à la première phrase, tandis que le PSI de source d'avis détecte l'arrivée massive d'`EchoAvis`. Une alerte critique est levée dans `audit.alertes` et affichée en bandeau sur les tableaux de bord Streamlit.
