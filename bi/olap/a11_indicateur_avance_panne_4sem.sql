-- A11 — Indicateur avancé KPI-07 : alerte sur la part des avis négatifs « panne » sur 4 semaines glissantes
WITH hebdo AS (
    SELECT
        a.sku,
        MAX(a.libelle_produit) AS produit,
        a.debut_semaine_iso,
        SUM(a.a_texte) AS avis_textuels_semaine,
        COALESCE(SUM(t.poids_avis_negatif) FILTER (WHERE t.code_theme = 'QUAL_PANNE'), 0) AS poids_panne_semaine
    FROM semantique.v_avis a
    LEFT JOIN semantique.v_themes_avis t
        ON t.id_avis = a.id_avis AND t.code_theme = 'QUAL_PANNE'
    WHERE a.debut_semaine_iso >= DATE '2025-01-06'
    GROUP BY a.sku, a.debut_semaine_iso
),
glissant AS (
    SELECT
        sku,
        produit,
        debut_semaine_iso,
        SUM(avis_textuels_semaine) OVER (
            PARTITION BY sku ORDER BY debut_semaine_iso ROWS BETWEEN 3 PRECEDING AND CURRENT ROW
        ) AS avis_4sem,
        SUM(poids_panne_semaine) OVER (
            PARTITION BY sku ORDER BY debut_semaine_iso ROWS BETWEEN 3 PRECEDING AND CURRENT ROW
        ) AS poids_panne_4sem
    FROM hebdo
)
SELECT
    sku,
    produit,
    debut_semaine_iso,
    avis_4sem,
    ROUND(poids_panne_4sem, 1) AS avis_panne_4sem,
    ROUND(poids_panne_4sem * 100.0 / NULLIF(avis_4sem, 0), 1) AS part_panne_4sem_pct
FROM glissant
WHERE avis_4sem >= 15 AND debut_semaine_iso >= DATE '2025-03-01'
ORDER BY part_panne_4sem_pct DESC, debut_semaine_iso ASC
LIMIT 15;
