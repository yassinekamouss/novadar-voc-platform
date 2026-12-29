-- A09 — Fonctions de fenêtre (LAG et moyenne mobile 3 mois) sur la note moyenne des avis du Petit électroménager
WITH mensuel AS (
    SELECT
        annee_mois,
        SUM(nb_avis) AS nb_avis,
        ROUND(SUM(note_sur_5) / NULLIF(SUM(nb_avis), 0), 2) AS note_moyenne,
        ROUND(SUM(est_avis_negatif) * 100.0 / NULLIF(SUM(nb_avis), 0), 1) AS part_negatifs_pct
    FROM semantique.v_avis
    WHERE categorie = 'Petit électroménager' AND annee IN (2024, 2025)
    GROUP BY annee_mois
)
SELECT
    annee_mois,
    nb_avis,
    note_moyenne,
    LAG(note_moyenne, 1) OVER (ORDER BY annee_mois) AS note_mois_prec,
    ROUND(AVG(note_moyenne) OVER (ORDER BY annee_mois ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS moyenne_mobile_3m,
    part_negatifs_pct
FROM mensuel
ORDER BY annee_mois;
