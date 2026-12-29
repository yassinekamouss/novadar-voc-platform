-- A06 — Second diagnostic OLAP : Drill-across entre les magasins Livraison et Satisfaction (S2 2025 & Région Sud)
WITH perf_transport AS (
    SELECT
        transporteur,
        SUM(colis_livres) AS colis_livres,
        ROUND(SUM(colis_a_temps) * 100.0 / NULLIF(SUM(colis_livres), 0), 1) AS livraison_a_temps_pct,
        ROUND(SUM(colis_endommages) * 100.0 / NULLIF(SUM(colis_livres), 0), 1) AS colis_endommages_pct
    FROM semantique.v_livraisons
    WHERE annee = 2025 AND semestre = 'S2'
    GROUP BY transporteur
),
nps_transport AS (
    SELECT
        transporteur,
        SUM(nb_reponses) AS reponses_nps,
        ROUND((SUM(est_promoteur) - SUM(est_detracteur)) * 100.0 / NULLIF(SUM(nb_reponses), 0), 1) AS nps_commandes_livrees
    FROM semantique.v_nps
    WHERE annee_commande = 2025 AND semestre_commande = 'S2' AND transporteur <> 'Aucun (Magasin)'
    GROUP BY transporteur
)
SELECT
    p.transporteur,
    p.colis_livres,
    p.livraison_a_temps_pct,
    p.colis_endommages_pct,
    n.reponses_nps,
    n.nps_commandes_livrees
FROM perf_transport p
LEFT JOIN nps_transport n USING (transporteur)
ORDER BY p.livraison_a_temps_pct DESC;
