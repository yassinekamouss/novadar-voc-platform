-- A08 — Analyse multi-niveaux de la livraison à temps par GROUPING SETS (Année, Région, Transporteur, Semestre)
SELECT
    annee,
    COALESCE(semestre, 'ANNÉE') AS semestre,
    COALESCE(region, 'NATIONAL') AS region,
    COALESCE(transporteur, 'TOUS TRANSPORTEURS') AS transporteur,
    SUM(colis_livres) AS colis,
    ROUND(SUM(colis_a_temps) * 100.0 / NULLIF(SUM(colis_livres), 0), 1) AS otd_pct,
    ROUND(SUM(colis_endommages) * 100.0 / NULLIF(SUM(colis_livres), 0), 1) AS casse_pct
FROM semantique.v_livraisons
WHERE annee IN (2024, 2025)
GROUP BY GROUPING SETS (
    (annee, semestre, region, transporteur),
    (annee, region),
    (annee)
)
ORDER BY annee, GROUPING(region), region, semestre, otd_pct ASC;
