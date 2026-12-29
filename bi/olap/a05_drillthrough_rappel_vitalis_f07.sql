-- A05 — Opération 6 du diagnostic OLAP : Drill-through vers la population de rappel Vitalis F07
-- Partie 1 : Bilan exact par référence Vitalis sous F07 (1 603 retours DEF et 7 489 unités non retournées chez les clients)
SELECT
    sku,
    MAX(libelle_produit) AS produit,
    SUM(unites_vendues) AS unites_vendues_f07,
    SUM(unites_retournees) AS unites_retournees_f07,
    SUM(unites_retournees_defaut) AS retours_defaut_f07,
    SUM(unites_vendues) - SUM(unites_retournees) AS population_active_rappel
FROM semantique.v_ventes_retours
WHERE groupe_produit = 'Gamme Vitalis' AND code_fournisseur = 'F07'
GROUP BY ROLLUP(sku)
ORDER BY GROUPING(sku), sku;
