-- A10 — Exploitation de la table de pont pondérée : répartition sans double comptage des avis négatifs 2025 par thème
SELECT
    code_theme,
    MAX(libelle_theme) AS theme,
    SUM(presence_avis_negatif) AS comptage_naif_avec_doublons,
    ROUND(SUM(poids_avis_negatif), 1) AS comptage_pondere_exact,
    ROUND(
        SUM(poids_avis_negatif) * 100.0
        / NULLIF(SUM(SUM(poids_avis_negatif)) OVER (), 0),
        1
    ) AS part_ponderee_pct
FROM semantique.v_themes_avis
WHERE annee = 2025 AND presence_avis_negatif = 1
GROUP BY code_theme
ORDER BY comptage_pondere_exact DESC;
