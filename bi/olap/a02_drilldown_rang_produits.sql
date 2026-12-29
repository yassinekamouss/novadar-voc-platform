-- A02 — Opération 3 du diagnostic OLAP : Drill-down sur les produits vendus à au moins 200 unités en 2025 (RANK)
WITH stats_produits AS (
    SELECT
        sku,
        MAX(libelle_produit) AS produit,
        MAX(categorie) AS categorie,
        SUM(unites_vendues) FILTER (WHERE annee = 2025) AS unites_2025,
        SUM(unites_retournees) FILTER (WHERE annee = 2025) AS retours_2025,
        ROUND(
            SUM(unites_retournees) FILTER (WHERE annee = 2025) * 100.0
            / NULLIF(SUM(unites_vendues) FILTER (WHERE annee = 2025), 0),
            1
        ) AS taux_retour_2025_pct,
        ROUND(
            SUM(unites_retournees_defaut) FILTER (WHERE annee = 2025) * 100.0
            / NULLIF(SUM(unites_vendues) FILTER (WHERE annee = 2025), 0),
            1
        ) AS taux_defaut_2025_pct,
        ROUND(
            SUM(unites_retournees) FILTER (WHERE date_commande >= DATE '2025-03-01') * 100.0
            / NULLIF(SUM(unites_vendues) FILTER (WHERE date_commande >= DATE '2025-03-01'), 0),
            1
        ) AS taux_depuis_mars_2025_pct
    FROM semantique.v_ventes_retours
    GROUP BY sku
    HAVING SUM(unites_vendues) FILTER (WHERE annee = 2025) >= 200
)
SELECT
    RANK() OVER (ORDER BY taux_retour_2025_pct DESC, unites_2025 DESC) AS rang,
    sku,
    produit,
    categorie,
    unites_2025,
    taux_retour_2025_pct,
    taux_defaut_2025_pct,
    taux_depuis_mars_2025_pct
FROM stats_produits
ORDER BY rang
LIMIT 10;
