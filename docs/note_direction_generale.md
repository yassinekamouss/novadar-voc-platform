# Note de Synthèse Décisionnelle à la Directrice Générale (1 Page)

**À l'attention de** : Madame la Directrice Générale — Comité de Direction NovaDar  
**De** : Équipe Projet Système Décisionnel & IA « Voix du Client »  
**Date** : Janvier 2026 (données consolidées et auditées jusqu'au 28/02/2026)  
**Objet** : Diagnostic des causes de la hausse des retours et du recul du NPS en 2025 — Options d'allocation du budget qualité 2026 (1 500 000 DH)

---

### 1. Constat Mesuré (Couche Sémantique Certifiée)
Entre 2024 et 2025, alors que les ventes progressent de **+10,9 %** (**92 166 → 102 195 unités** sur **66 140 commandes**, CA net de **171,5 MDH**), trois indicateurs directeurs décrochent par rapport aux cibles fin 2026 (**taux de retour < 5,5 %**, **NPS > 40**) :
* **Taux de retour global** : passe de **5,2 % à 6,8 %** (**4 828 → 6 915 unités retournées**, soit **+2 087 unités** ; remboursements décaissés en hausse de **6,33 MDH à 8,89 MDH**).
* **Net Promoter Score (NPS)** : recule de **39,9 à 36,6** (-3,3 points), accompagné d'une hausse de la pression SAV (**8,4 → 9,4 tickets pour 100 commandes**, délai médian **33,4 h → 37,2 h**).
* **Note moyenne Petit Électroménager** : chute de **3,78 à 3,56 / 5** (moyenne enseigne : **3,78 → 3,67 / 5**).

---

### 2. Deux Causes Racines Identifiées et Quantifiées

1. **Cause n°1 — Défaillance industrielle de la gamme Vitalis sous le fournisseur F07 (61 % d'effet taux pur / 64 % de la hausse brute des retours)** :
   * Sur les **+2 087** retours supplémentaires, la croissance générale d'activité (effet volume) explique **+516 unités (25 %)**. La dégradation intrinsèque de la **gamme Vitalis** (*Blenders 600 & 800 Pro, Hachoir 300*) ajoute **+1 280 retours par pur effet taux (61 %)** — soit **+1 334 retours bruts (64 %)** — contre **+291 (14 %)** pour tout le reste du catalogue (hors Vitalis, le taux de retour enseigne reste maîtrisé à **5,6 %**).
   * Depuis le transfert de fabrication de **`F03` vers `F07` le 01/03/2025** (*CR comité qualité du 12/02/2025*, lancé malgré l'absence du test d'endurance de 500 cycles), le taux de retour des Blenders Vitalis bondit de **~4,7–5,0 % à 22,9 %** (le fournisseur `F07` culminant à **20,9 %** en 2025).
   * *Preuves convergentes* : **525,3 avis négatifs pondérés** citent une panne (`QUAL_PANNE`, n°1 des irritants NLP : odeur de brûlé, arrêt moteur) ; l'*Audit confidentiel de septembre 2025* établit un défaut de soudure du bobinage moteur. **7 489 produits Vitalis F07** vendus non retournés (**dont 5 351 blenders**) sont actuellement chez nos clients, dont le NPS tombe à **17,5** (contre **38,7** ailleurs).

2. **Cause n°2 — Rupture de qualité de service logistique dans la région Sud (SahelLog)** :
   * Depuis le transfert des livraisons du Sud (*Marrakech, Agadir, Essaouira*) au transporteur **SahelLog le 01/07/2025** (*CR du 18/06/2025*), la livraison à temps au S2 2025 s'effondre de **91,1 % à 70,9 %** (seuil contractuel : **90 %**, clause de résiliation : **< 85 % sur 3 mois**, *Avenant du 30/06/2025*), avec **4,7 % de colis endommagés** (vs **0,9 %** chez RapidColis).
   * Le NPS de la région **Sud** décroche de **32,6 à 21,2** (NPS des livraisons SahelLog : **10,5** ; **424,2 avis négatifs pondérés** sur `LIV_RETARD`). *Hors Vitalis F07 et hors livraisons Sud, le NPS 2025 de NovaDar atteint **41,3** (au-dessus de la cible de 40).*

---

### 3. Options Chiffrées dans l'Enveloppe de 1 500 000 DH (Catalogue & Optimisation MILP)

| Option Décisionnelle | Portefeuille d'actions engagées | Coût total | Effet attendu & Risque résiduel |
|---|---|---|---|
| **Option A (Recommandée — Traitement conjoint des 2 causes)** | **A2** Contrôle qualité à réception F07 (**180 000 DH**) + **A3** Retour immédiat à *AtlasExpress* dans le Sud (~10 300 colis × 9 DH = **92 700 DH**) + **A1** Rappel & échange proactif de **2 920 Blenders Vitalis F07** (**1 226 400 DH**) | **1 499 100 DH** *(reliquat 900 DH)* | Rétablit l'OTD Sud vers **~90 %** de façon certaine, plafonne les futurs lots F07 à 8 % et neutralise ~55 % du parc blenders à haut risque. |
| **Option B (Alternative — Priorité rappel maximal & pénalités)** | **A2** Contrôle réception F07 (**180 000 DH**) + **A4** Pénalités contractuelles & plan de progrès SahelLog (**60 000 DH**) + **A1** Rappel de **3 000 Blenders Vitalis F07** (**1 260 000 DH**) | **1 500 000 DH** *(reliquat 0 DH)* | +80 blenders rappelés, mais le redressement logistique du Sud (+8 pts OTD) **n'est pas garanti** et laisserait SahelLog sous le seuil de 80 %. |

### 4. Hypothèses Explicites et Décision Attendue
* **Hypothèses & Limites** : Les gains unitaires des actions (`A1` à `A4`) proviennent des estimations du catalogue du comité qualité (non encore mesurés par essai contrôlé chez NovaDar) ; la baisse apparente des tickets en février 2026 (`6,3/j` vs `18,3/j`) résulte uniquement du filtrage FAQ du nouvel outil Helpdesk v2 et non d'une amélioration spontanée.
* **Décision soumise au Comité** : **Valider l'Option A (1 499 100 DH)** et activer la résiliation sans préavis fautif de SahelLog. Fermer la boucle de pilotage en suivant chaque mois sur le tableau de bord stratégique les mêmes indicateurs : **KPI-01** (taux de retour PEM < 5,5 %), **KPI-06** (OTD Sud ≥ 90 %) et **KPI-02** (NPS > 40).
