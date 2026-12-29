-- A01 — Opérations 1 & 2 du diagnostic OLAP : Roll-up au niveau enseigne puis Drill-down par catégorie (ROLLUP)
SELECT
    COALESCE(categorie, 'TOUTES CATÉGORIES (ROLLUP)') AS perimetre,
    SUM(unites_vendues) FILTER (WHERE annee = 2024) AS unites_2024,
    ROUND(
        SUM(unites_retournees) FILTER (WHERE annee = 2024) * 100.0
        / NULLIF(SUM(unites_vendues) FILTER (WHERE annee = 2024), 0),
        1
    ) AS taux_retour_2024_pct,
    SUM(unites_vendues) FILTER (WHERE annee = 2025) AS unites_2025,
    ROUND(
        SUM(unites_retournees) FILTER (WHERE annee = 2025) * 100.0
        / NULLIF(SUM(unites_vendues) FILTER (WHERE annee = 2025), 0),
        1
    ) AS taux_retour_2025_pct,
    ROUND(
        (SUM(unites_retournees) FILTER (WHERE annee = 2025) * 100.0 / NULLIF(SUM(unites_vendues) FILTER (WHERE annee = 2025), 0))
        - (SUM(unites_retournees) FILTER (WHERE annee = 2024) * 100.0 / NULLIF(SUM(unites_vendues) FILTER (WHERE annee = 2024), 0)),
        1
    ) AS evolution_pts
FROM semantique.v_ventes_retours
WHERE annee IN (2024, 2025)
GROUP BY ROLLUP(categorie)
ORDER BY GROUPING(categorie), taux_retour_2025_pct DESC;
