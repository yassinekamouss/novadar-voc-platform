# Dossier des Besoins Décisionnels et de Gouvernance des Données (Lot 1)

**Projet** : Plateforme Décisionnelle & Assistant BI Conversationnel « Voix du Client » — **NovaDar**  
**Période couverte par les données** : `01/01/2022` au `28/02/2026`  
**Référentiel réglementaire** : Loi marocaine n° 09-08 relative à la protection des personnes physiques à l'égard du traitement des données à caractère personnel.

---

## 1. Déclinaison de la Question Décisionnelle

Lors du comité de direction de janvier 2026, la Directrice Générale de NovaDar pose le problème stratégique suivant :

> *« En 2025, notre taux de retour est passé de 5,2 % à 6,8 % des unités vendues, notre NPS a reculé de 40 à 37, et la note moyenne des avis du petit électroménager est tombée de 3,78 à 3,56 sur 5. Que se passe-t-il ? Sur quelles causes faut-il agir en priorité, et quelle part de notre budget qualité 2026 de 1,5 MDH faut-il engager ? »*

Conformément à la démarche SID/BI (cycle de Kimball), nous déclinons cette problématique en **5 axes de décision** pilotés par des acteurs identifiés, puis en **14 questions analytiques** structurées dans la matrice des besoins.

### 1.1 Matrice des Besoins Analytiques

| ID | Décision à éclairer | Décideur (Fréquence) | Question d'analyse métier | Mesure / Indicateur | Axes d'analyse & Niveau de détail (Grain requis) | Table(s) de faits cible | Analyse OLAP |
|---|---|---|---|---|---|---|---|
| **Q01** | Cadrer l'ampleur de la dégradation qualité et financière | Directrice Générale (Mensuelle) | Quelle est l'évolution du taux de retour et du coût des remboursements par rapport à la cible de 5,5 % ? | Taux de retour (%), Montant remboursé (DH) | Mois, Trimestre, Année, Catégorie (Grain : ligne vente/retour) | `fait_vente`, `fait_retour` | `A01` (Roll-up / Drill-down) |
| **Q02** | Identifier les familles et références produits défaillantes | Chefs de catégorie (Mensuelle) | Quels produits de plus de 200 unités vendues présentent les plus forts taux de retour et de défaut ? | Taux de retour (%), Taux de retour pour défaut (%) | Catégorie → Sous-catégorie → Produit, Mois | `fait_vente`, `fait_retour` | `A02` (Drill-down & `RANK`) |
| **Q03** | Renégocier, auditer ou changer un fournisseur industriel | Direction des Achats & Qualité (Trimestrielle) | Quel est le taux de retour par fournisseur en rattachant chaque vente au fournisseur actif à la date d'achat ? | Taux de retour par version fournisseur (%) | Fournisseur (version **SCD 2**), Produit, Année | `fait_vente`, `fait_retour`, `dim_produit` | `A03` (Dice SCD 2) |
| **Q04** | Isoler le fait générateur temporel et la nature des retours | Responsable Qualité (Mensuelle) | Quand et sur quels motifs précis (défaut, casse, non-conformité, rétractation) la hausse des retours s'est-elle déclenchée ? | Unités retournées, Part par motif (%) | Motif de retour × Mois de vente, Catégorie | `fait_retour`, `fait_vente` | `A04` (Pivot Motif × Mois) |
| **Q05** | Dimensionner une campagne de rappel / échange proactif | Direction Générale & Qualité (Ponctuelle) | Combien d'unités du lot défaillant (Vitalis F07) ont été retournées pour défaut et combien sont encore chez les clients ? | Unités retournées DEF, Unités actives non retournées | Commande, Produit, Région, Date de vente (Ligne unitaire) | `fait_vente`, `fait_retour` | `A05` (Drill-through) |
| **Q06** | Sanctionner ou remplacer un prestataire de transport | Directeur Logistique (Hebdomadaire / Mensuelle) | Quel est le respect des délais promis (OTD) et le taux de colis endommagés par transporteur et par région ? | Livraison à temps (%), Taux de colis endommagés (%) | Région → Ville, Transporteur, Semaine / Semestre | `fait_livraison` | `A06` (Cube Transport) |
| **Q07** | Piloter la recommandation client par segment et canal | Directrice Expérience Client (Mensuelle) | Comment évolue le NPS selon la région, le canal de vente et l'ancienneté/fidélité du client ? | NPS, % Promoteurs, % Détracteurs | Région, Canal, Segment de fidélité (**SCD 2**), Trimestre | `fait_reponse_nps`, `dim_client` | `A07` (`CUBE` / `GROUPING SETS`) |
| **Q08** | Relier la performance opérationnelle (transport/produit) au NPS | Directrice Générale & CX (Trimestrielle) | Dans quelle mesure les retards transporteurs du Sud et les achats Vitalis F07 expliquent-ils la chute du NPS ? | Livraison à temps (%), Colis endommagés (%), NPS croisé | Région, Transporteur, Cohorte produit commande, Semestre | `fait_livraison` × `fait_reponse_nps` × `fait_vente` | `A08` (Drill-across) |
| **Q09** | Surveiller la réputation produit et l'impact des plateformes d'avis | Chefs de catégorie & Marketing (Mensuelle) | Comment évolue la note moyenne sur 5 par catégorie et par source d'avis après harmonisation des échelles ? | Note moyenne (/5), Volume d'avis, % Avis négatifs (≤ 2/5) | Catégorie → Produit, Source (`site`, `EchoAvis`), Mois | `fait_avis` | `A09` (`LAG` évolution) |
| **Q10** | Quantifier sans double comptage les irritants exprimés par écrit | Directrice Expérience Client (Mensuelle) | Quelle est la répartition exacte des avis négatifs par thème métier (panne, retard, finition, SAV…) ? | Poids pondéré d'avis négatifs, Part du thème (%) | Thème → Sous-thème, Catégorie, Produit, Mois | `fait_avis`, `pont_verbatim_theme` | `A10` (Table de pont pondérée) |
| **Q11** | Détecter précocement une dérive qualité avant la vague de retours | Responsable Qualité & SAV (Hebdomadaire) | Quels produits voient leur part d'avis négatifs mentionnant une « panne » progresser sur 4 semaines glissantes ? | Part d'avis « panne » 4 sem. glissantes (%) | Produit, Semaine ISO | `fait_avis`, `pont_verbatim_theme` | `A11` (Fenêtre glissante) |
| **Q12** | Dimensionner les équipes du Service Client et leurs SLA | Responsable Service Client (Hebdomadaire) | Comment évoluent la pression de contact (tickets / 100 commandes), le délai médian de résolution et le CSAT ? | Tickets / 100 cmd, Délai médian (h), CSAT (% notes 4–5) | Catégorie de ticket, Canal SAV, Priorité, Semaine / Mois | `fait_ticket`, `fait_vente` | `A12` (Drill-across SAV) |
| **Q13** | Décomposer mathématiquement une variation annuelle | Directrice Générale (Annuelle / Ad-hoc IA) | Quelle part de la hausse des retours (+2 087 unités) provient de la croissance des ventes (effet volume) vs de la dégradation qualité (effet taux) ? | Effet volume (unités), Effet taux par groupe (unités, %) | Groupe produit (`Vitalis` vs `Autres`), Période N vs N-1 | Couche `semantique` (`decomposer_ecart`) | `A13` (Décomposition d'écart) |
| **Q14** | Allouer de manière optimale l'enveloppe qualité de 1,5 MDH | Comité de Direction (Annuelle) | Quelle combinaison d'actions du catalogue maximise la réduction des retours et le gain NPS sous contrainte de 1,5 MDH ? | Coût engagé (DH), Retours évités estimés, Impact NPS | Action corrective (`A1`..`A7`), Périmètre cible | `dim_action` / `catalogue_actions` | Lot 7 & Module Analytics |

---

## 2. Fiches des 8 Indicateurs Clés de Performance (KPI)

Chaque KPI est défini **une seule fois** dans la couche sémantique (`semantique.v_*`) à partir de composantes strictement additives (numérateur et dénominateur sommés au grain demandé avant division). Ils couvrent les **4 perspectives du Balanced Scorecard (BSC)** et incluent **3 indicateurs avancés** (*leading indicators*) permettant d'agir avant la dégradation annuelle.

| Code | Intitulé du KPI | Perspective BSC | Type | Formule exacte (Couche sémantique) | Source entité | Cible 2026 | Seuil d'alerte | Responsable (Owner) | Décision associée |
|---|---|---|---|---|---|---|---|---|---|
| **KPI-01** | **Taux de retour produit** | Processus internes | Retardé | $\frac{\sum \text{unités retournées (rattachées à la vente)}}{\sum \text{unités vendues}} \times 100$ | `semantique.v_ventes_retours` | **< 5,5 %** | **> 6,0 %** (Critique ≥ 6,5 %) | Direction Qualité & Achats | Q01, Q02, Q03 — Audit fournisseur / Rappel lot |
| **KPI-02** | **Net Promoter Score (NPS)** | Clients | Retardé | $\frac{\sum \text{est\_promoteur (9-10)} - \sum \text{est\_detracteur (0-6)}}{\sum \text{réponses NPS}} \times 100$ | `semantique.v_nps` | **> 40,0** | **< 38,0** (Critique < 35,0) | Directrice Expérience Client | Q07, Q08 — Plan de reconquête régional / produit |
| **KPI-03** | **Note moyenne des avis (/5)** | Clients | Retardé | $\frac{\sum (\text{note} \times 5 / \text{échelle})}{\text{nombre d'avis dédoublonnés}}$ | `semantique.v_avis` | **≥ 3,80 / 5** | **< 3,65 / 5** | Chefs de Catégorie | Q09 — Refonte fiche produit ou retrait catalogue |
| **KPI-04** | **Coût financier des remboursements** | Financière | Retardé | $\sum \text{montant\_rembourse\_dh}$ (et ratio $\div \text{CA net}$) | `semantique.v_ventes_retours` | **< 4,5 % du CA** | **> 5,0 % du CA** (8,89 MDH en 2025) | Direction Financière & DG | Q01, Q14 — Arbitrage enveloppe qualité 1,5 MDH |
| **KPI-05** | **Délai médian de résolution SAV** | Processus internes | Retardé | $\text{PERCENTILE\_CONT}(0.5)$ de $(\text{clôture} - \text{ouverture})$ en heures | `semantique.v_tickets` | **≤ 34,0 h** (SLA charte < 48 h) | **> 36,0 h** (Critique > 42,0 h) | Responsable Service Client | Q12 — Renfort temporaire conseillers (Action A6) |
| **KPI-06** | **Livraison à temps (OTD hebdo)** | Processus internes | **Avancé** | $\frac{\sum \text{colis livrés avec } \text{date\_livraison} \le \text{date\_promise}}{\sum \text{colis livrés}} \times 100$ | `semantique.v_livraisons` | **≥ 92,0 %** | **< 90,0 %** (Pénalités) / **< 85 %** (Résiliation) | Directeur Logistique | Q06, Q08 — Pénalités ou bascule transporteur (A3/A4) |
| **KPI-07** | **Alerte « Panne » (4 sem. glissantes)** | Apprentissage & Qualité | **Avancé** | $\frac{\sum_{t-3}^{t} \text{poids avis négatifs thème QUAL\_PANNE}}{\sum_{t-3}^{t} \text{avis avec texte}} \times 100$ | `semantique.v_themes_avis` | **< 4,0 %** | **≥ 6,0 %** ou hausse **+50 %** sur 4 sem. | Responsable Qualité & IA | Q10, Q11 — Blocage préventif lot en entrepôt (A2) |
| **KPI-08** | **Pression SAV (Tickets / 100 cmd)** | Processus & Apprentissage | **Avancé** | $\frac{\text{nombre de tickets ouverts sur la période}}{\text{nombre de commandes distinctes}} \times 100$ | `semantique.v_pression_sav` | **≤ 8,0** | **> 9,0** (rupture d'outil suivie à part) | Responsable Service Client | Q12 — Diagnostic cause racine & FAQ proactive |

> **Indicateurs complémentaires du Balanced Scorecard (Perspective Apprentissage & Développement)** :  
> Outre **KPI-07**, le tableau de bord stratégique suit la **Couverture des verbatims classifiés et surveillés sans dérive** (cible : 100 % des textes non vides scorés avec $\text{PSI} < 0,25$) et l'**Engagement des actions correctives validées** (budget engagé / 1,5 MDH).

---

## 3. Arbitrages Métier du Data Owner et Gouvernance des Rôles

### 3.1 Quatre Définitions Métier Arbitrées et Verrouillées

1. **Rattachement temporel du taux de retour → Date de vente (et non date de retour)** :
   * *Décision* : Le taux de retour d'une période $P$ rapporte les unités retournées **issues des lignes de commande vendues durant $P$** au total des unités vendues durant $P$.
   * *Justification* : Un retour intervient entre 3 et 30 jours après l'achat. Rattacher les retours à leur date de réception en entrepôt gonflerait artificiellement le taux de retour de décembre/janvier suite au pic du *Black Friday* de fin novembre, et masquerait la date exacte de mise en vente d'un lot fournisseur défectueux (`01/03/2025`).
   * *Remarque* : La comptabilité des décaissements suit par ailleurs le montant remboursé par date de retour (`8,89 MDH` décaissés en 2025), mais le KPI qualité **KPI-01** est strictement cohorté par date de vente (`5,2 %` en 2024, `6,8 %` en 2025).

2. **Unicité client (MDM — Master Data Management)** :
   * *Constat* : `crm/clients.csv` contient `52 700` fiches dont `700` doublons créés lors de réinscriptions (email en majuscules, préfixe téléphonique international `+212` au lieu de `0`).
   * *Règle de rapprochement* : Clé d'identité canonique = `LOWER(TRIM(email))` complétée par la normalisation du téléphone marocain `REGEXP_REPLACE(telephone, '^\+212', '0')`.
   * *Règle de survivance* : Conservation de l'identifiant maître (`id_client_maitre`) correspondant à la fiche ayant la `date_creation` la plus ancienne (puis le plus petit `id_client`). Une table de transcodification rattache toutes les commandes, avis, réponses NPS et tickets des identifiants secondaires (`C90xxx`) au client maître, tout en archivant les 700 doublons dans `argent.anomalies_clients_doublons`.

3. **Périmètre d'un avis exploitable** :
   * *Dédoublonnage* : `342` avis soumis deux fois (même triplet `(id_commande, sku, texte)` avec un nouvel `id_avis` en `AV90xxxx`) sont fusionnés en conservant la première soumission.
   * *Avis sans texte (`139` cas)* : Ils expriment une note valide et sont **inclus** dans le calcul de la note moyenne (**KPI-03** : `3,78` en 2024, `3,67` en 2025), mais marqués `a_texte = FALSE` et **exclus** de la classification thématique NLP et de l'index RAG.

4. **Harmonisation des échelles de notation (`EchoAvis`) et ruptures d'outils (`Helpdesk`)** :
   * *Conversion sur 5* : Depuis le `02/02/2026`, la plateforme `EchoAvis` livre des notes sur 10 (`echelle = 10`, `475` avis). Toute note est convertie en couche `argent` selon $\text{note\_sur\_5} = \frac{\text{note} \times 5}{\text{echelle}}$, puis contrôlée dans l'intervalle $[1 ; 5]$.
   * *Rupture de série Tickets du `02/02/2026`* : Le nouvel outil de support filtre les demandes simples par FAQ automatique (divisant le flux quotidien par ~3, de `18,3` à `6,3` tickets/jour), renomme les colonnes (`ticket_id`, `code_motif`, `csat`) et tronque la description à la première phrase. Cette rupture est **bloquée automatiquement** au chargement, validée par le Data Steward avec motif tracé, et **signalée par un bandeau explicite** sur les tableaux de bord pour interdire toute interprétation erronée d'une « baisse des réclamations ».

### 3.2 Répartition des Rôles de Gouvernance

| Rôle de Gouvernance | Acteur projet / Métier | Responsabilités concrètes dans le système NovaDar |
|---|---|---|
| **Data Owner** | Directrice Expérience Client & Chef de Projet | Arbitre les définitions métier des 8 KPI, fixe les cibles/seuils, autorise les habilitations par rôle, valide les notes de décision générées par l'agent IA. |
| **Data Steward** | Responsable Qualité des Données & Analyste BI | Maintient le dictionnaire métier et les tables de transcodification (motifs retour, catégories tickets, anciens SKU), instruit les alertes de volume (ex. validation tracée du `02/02/2026`), audite les ~5 % d'erreurs d'annotation NLP et les alertes de dérive PSI. |
| **Data Custodian** | Ingénieur Data & MLOps | Implémente le chiffrement/pseudonymisation, le masquage regex des PII, les rôles RBAC PostgreSQL au moindre privilège, les tests dbt et la bascule atomique Bleu/Vert. |

---

## 4. Dictionnaire des Données Sources et Règles de Qualité

| Source | Format & Granularité brute | Clé naturelle | Défauts présents dans les bruts | Règle de traitement automatique (Pipeline ELT) | Dimension Qualité |
|---|---|---|---|---|---|
| `ventes/` | CSV annuel/mensuel/jour — ligne de commande | `(id_commande, num_ligne)` | Séparateur `;` et virgule décimale en 2022–2023 ; anciens SKU avant `01/01/2024` ; fichier `ventes_20260115 (1).csv` livré en double | Auto-détection séparateur/décimale ; jointure `correspondance_codes_articles` ; rejet du fichier doublon par empreinte **SHA-256** | Exactitude, Unicité, Cohérence |
| `retours/` | CSV — retour sur ligne | `id_retour` | 16 variantes de motifs (`DEF`, `DEFECT`, `Défectueux`, `01`…) ; anciens SKU pré-2024 | Transcodification vers les 5 codes officiels (`DEF`, `NCD`, `ABI`, `RET`, `ERR`) ; mapping SKU ; contrôle `quantite_retournee <= quantite_vendue` | Cohérence, Intégrité |
| `livraisons/` | JSONL — événement de suivi colis | `(id_commande, evenement, horodatage)` | `4 371` événements transmis deux fois ; horodatages avec fuseau `+01:00` (SahelLog) ou sans fuseau | Normalisation timestamp local sans fuseau ; dédoublonnage exact ; agrégation en instantané cumulatif par commande | Unicité, Fraîcheur |
| `avis/` | JSONL — avis produit client | `id_avis` (métier : `id_commande, sku, texte`) | `342` doublons ; `139` textes vides ; `475` notes sur 10 ; emails & téléphones dans ~3 % des textes ; **1 injection de prompt** (oct. 2025) | Dédoublonnage métier ; conversion `/5` ; masquage regex PII ; détection et neutralisation des consignes d'injection | Unicité, Validité, Confidentialité |
| `avis_annotes` | CSV — 3 000 avis étiquetés | `id_avis` | ~5 % de bruit d'étiquetage par l'équipe qualité | Détection par probabilité hors-échantillon croisée (`ml/audit_annotations.py`) ; rapport au Data Steward sans modification manuelle du fichier | Exactitude, Traçabilité |
| `nps/` | CSV — enquête J+8 | `id_reponse` | Emails/téléphones éventuels dans le champ `verbatim` | Calcul indicateurs `0/1` promoteur/détracteur ; masquage regex PII sur `verbatim` | Validité, Confidentialité |
| `tickets/` | CSV — ticket helpdesk | `id_ticket` / `ticket_id` | Fichier vide le `14/01/2026` ; 11 variantes de catégories ; 2 formats de date ; nouvel outil le `02/02/2026` (volume ÷ 3, colonnes renommées, texte tronqué) ; **1 injection de prompt** (`20/11/2025`) | Blocage fichier vide ; blocage chute volume < 50 % moy. 30j + `forcer` tracé ; harmonisation schéma/dates/catégories ; masquage PII ; neutralisation injection | Complétude, Cohérence, Sécurité |
| `crm/` | CSV — fiches clients & segments annuels | `id_client`, `(id_client, date_effet)` | `700` clients en double (email majuscules, tél `+212`) ; données nominatives directes | Résolution d'entités MDM → `52 000` clients uniques ; pseudonymisation SHA-256 ; historisation **SCD 2** des segments | Unicité, Confidentialité |
| `documents/` | Markdown + front-matter YAML (11 fichiers) | `nom_fichier` | 3 niveaux (`public`, `interne`, `confidentiel`) ; **1 injection de prompt** dans `cr_comite_qualite_2025-12-10.md` | Filtrage RBAC strict **avant** recherche vectorielle/BM25 ; marquage et neutralisation des segments contenant une injection | Sécurité, Confidentialité |

---

## 5. Matrice de Sensibilité et Conformité Loi 09-08 (Données Personnelles & Textes)

Aucune donnée nominative ne quitte le périmètre interne et aucun identifiant direct n'est exposé dans les couches `or`, `semantique`, l'index `rag` ou les requêtes envoyées à l'API LLM **Gemini**.

| Donnée / Attribut | Localisation brute | Niveau de sensibilité | Traitement de protection (Pipeline & Base) | Accès `bi_lecteur` / `assistant_lecteur` | Envoi autorisé vers API Gemini ? |
|---|---|---|---|---|---|
| `nom`, `prenom` client | `crm/clients.csv` | **Critique (PII directe)** | Conservés uniquement en `raw` (accès `voc_admin` seul). Supprimés dès `or.dim_client` au profit d'une empreinte irréversible `hash_client`. | **Interdit (Absent)** | **Jamais** |
| `email`, `telephone` CRM | `crm/clients.csv` | **Critique (PII directe)** | Normalisés en `argent` uniquement pour le rapprochement MDM, puis hachés (`SHA-256`) ; jamais copiés en `or` ni `semantique`. | **Interdit (Absent)** | **Jamais** |
| Téléphones & courriels dans les verbatims | `avis.texte`, `tickets.description`, `nps.verbatim` | **Critique (PII libre non structurée)** | Remplacés en couche `argent` par `[TÉLÉPHONE]` et `[COURRIEL]` via expressions régulières validées par un test dbt bloquant (`test_zero_pii_textes`). | Texte **masqué uniquement** | Extraits **masqués uniquement** |
| Documents `confidentiel` (Audit F07, Contrat SahelLog, Note Budget) | `documents/*.md` | **Confidentiel Entreprise** | Filtrage pré-recherche par rôle : autorisés uniquement pour `direction_generale` (et domaine métier concerné selon matrice RBAC). | Invisible aux magasins | Uniquement si rôle = `direction_generale` |
| Agrégats KPI & Métriques magasins/régions | `semantique.v_*` | **Interne / Restreint par région** | Rôles PostgreSQL dédiés (`resp_nord`, `resp_sud`, etc.) filtrés au niveau des lignes SQL sur leur région d'affectation. | Filtré selon le rôle SQL | Agrégats anonymes uniquement |
