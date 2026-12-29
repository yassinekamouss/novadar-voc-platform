{{ config(post_hook="alter view {{ this }} set (security_barrier = true)") }}

select
    fl.id_commande,
    fl.date_commande,
    fl.date_expedition,
    fl.date_promise,
    fl.date_livraison,
    dd.annee,
    dd.semestre,
    dd.annee_semestre,
    dd.trimestre,
    dd.annee_mois,
    dd.debut_semaine_iso,
    dt.transporteur,
    dg.region,
    dg.ville,
    dcan.code_canal as canal,
    fl.nb_colis,
    fl.est_livre as colis_livres,
    fl.est_livre_a_temps as colis_a_temps,
    fl.est_endommage as colis_endommages,
    fl.nb_echecs_livraison,
    fl.delai_livraison_jours
from {{ ref('fait_livraison') }} fl
inner join {{ ref('dim_date') }} dd on dd.id_date = fl.id_date_commande
inner join {{ ref('dim_transporteur') }} dt on dt.id_transporteur = fl.id_transporteur
inner join {{ ref('dim_geographie') }} dg on dg.id_geographie = fl.id_geographie
inner join {{ ref('dim_canal') }} dcan on dcan.id_canal = fl.id_canal
where {{ filtre_region('dg.region') }}
