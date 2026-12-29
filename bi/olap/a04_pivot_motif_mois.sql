-- A04 — Opération 5 du diagnostic OLAP : Pivot Motif × Mois sur le Petit électroménager en 2025 + évolution mensuelle
WITH retours_motif_mois AS (
    SELECT
        annee_mois_vente AS annee_mois,
        SUM(unites_retournees) FILTER (WHERE code_motif = 'DEF') AS motif_defectueux,
        SUM(unites_retournees) FILTER (WHERE code_motif = 'RET') AS motif_retractation,
        SUM(unites_retournees) FILTER (WHERE code_motif NOT IN ('DEF', 'RET')) AS autres_motifs
    FROM semantique.v_retours_motifs
    WHERE annee_vente = 2025 AND categorie = 'Petit électroménager'
    GROUP BY annee_mois_vente
),
ventes_pem_mois AS (
    SELECT
        annee_mois,
        SUM(unites_vendues) AS unites_vendues,
        ROUND(SUM(unites_retournees) * 100.0 / NULLIF(SUM(unites_vendues), 0), 1) AS taux_retour_pem_pct
    FROM semantique.v_ventes_retours
    WHERE annee = 2025 AND categorie = 'Petit électroménager'
    GROUP BY annee_mois
)
SELECT
    v.annee_mois,
    v.unites_vendues,
    COALESCE(r.motif_defectueux, 0) AS defectueux_def,
    COALESCE(r.motif_retractation, 0) AS retractation_ret,
    COALESCE(r.autres_motifs, 0) AS autres_motifs,
    v.taux_retour_pem_pct,
    ROUND(v.taux_retour_pem_pct - LAG(v.taux_retour_pem_pct) OVER (ORDER BY v.annee_mois), 1) AS variation_mensuelle_pts
FROM ventes_pem_mois v
LEFT JOIN retours_motif_mois r USING (annee_mois)
ORDER BY v.annee_mois;
