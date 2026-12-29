-- A07 — Cube multidimensionnel du NPS par région de livraison, canal et segment de fidélité SCD 2 (CUBE)
SELECT
    COALESCE(region_livraison, 'TOUTES RÉGIONS') AS region_livraison,
    COALESCE(canal, 'TOUS CANAUX') AS canal,
    COALESCE(segment_fidelite, 'TOUS SEGMENTS') AS segment_fidelite,
    SUM(nb_reponses) AS reponses,
    ROUND((SUM(est_promoteur) - SUM(est_detracteur)) * 100.0 / NULLIF(SUM(nb_reponses), 0), 1) AS nps
FROM semantique.v_nps
WHERE annee = 2025
GROUP BY CUBE(region_livraison, canal, segment_fidelite)
HAVING SUM(nb_reponses) >= 200
ORDER BY GROUPING(region_livraison), GROUPING(canal), GROUPING(segment_fidelite), nps ASC
LIMIT 25;
