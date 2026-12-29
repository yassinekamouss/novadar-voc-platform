-- A12 — Décomposition mathématique de l'écart des retours 2024 -> 2025 (Effet Volume vs Effet Taux par groupe de produits)
WITH totaux AS (
    SELECT
        SUM(unites_vendues) FILTER (WHERE annee = 2024) AS u24_tot,
        SUM(unites_retournees) FILTER (WHERE annee = 2024) AS r24_tot,
        SUM(unites_vendues) FILTER (WHERE annee = 2025) AS u25_tot,
        SUM(unites_retournees) FILTER (WHERE annee = 2025) AS r25_tot
    FROM semantique.v_ventes_retours
    WHERE annee IN (2024, 2025)
),
groupes AS (
    SELECT
        groupe_produit,
        SUM(unites_vendues) FILTER (WHERE annee = 2024)::numeric AS u24,
        SUM(unites_retournees) FILTER (WHERE annee = 2024)::numeric AS r24,
        SUM(unites_vendues) FILTER (WHERE annee = 2025)::numeric AS u25,
        SUM(unites_retournees) FILTER (WHERE annee = 2025)::numeric AS r25
    FROM semantique.v_ventes_retours
    WHERE annee IN (2024, 2025)
    GROUP BY groupe_produit
)
SELECT
    groupe_produit,
    r24::int AS retours_2024,
    r25::int AS retours_2025,
    (r25 - r24)::int AS variation_totale,
    ROUND((u25 - u24) * (r24 / u24))::int AS effet_volume_unites,
    ROUND(u25 * ((r25 / u25) - (r24 / u24)))::int AS effet_taux_unites,
    ROUND(u25 * ((r25 / u25) - (r24 / u24)) * 100.0 / (SELECT r25_tot - r24_tot FROM totaux), 1) AS part_hausse_effet_taux_pct
FROM groupes
ORDER BY effet_taux_unites DESC;
