-- A03 — Opération 4 du diagnostic OLAP : Dice sur la version du fournisseur valide à la date de vente (SCD Type 2)
SELECT
    code_fournisseur,
    MAX(raison_sociale_fournisseur) AS fournisseur,
    SUM(unites_vendues) AS unites_vendues_2025,
    SUM(unites_retournees) AS unites_retournees_2025,
    SUM(unites_retournees_defaut) AS retours_defaut_2025,
    ROUND(SUM(unites_retournees) * 100.0 / NULLIF(SUM(unites_vendues), 0), 1) AS taux_retour_pct,
    ROUND(SUM(unites_retournees_defaut) * 100.0 / NULLIF(SUM(unites_vendues), 0), 1) AS taux_defaut_pct
FROM semantique.v_ventes_retours
WHERE annee = 2025
GROUP BY code_fournisseur
ORDER BY taux_retour_pct DESC;
