{{ config(post_hook="{{ cle_primaire('id_commande') }}") }}

select
    l.id_commande,
    to_char(l.date_commande, 'YYYYMMDD')::int as id_date_commande,
    coalesce(to_char(l.date_expedition, 'YYYYMMDD')::int, -1) as id_date_expedition,
    coalesce(to_char(l.date_promise, 'YYYYMMDD')::int, -1) as id_date_promise,
    coalesce(to_char(l.date_livraison, 'YYYYMMDD')::int, -1) as id_date_livraison,
    l.date_commande,
    l.date_expedition,
    l.date_promise,
    l.date_livraison,
    coalesce(dt.id_transporteur, -1) as id_transporteur,
    coalesce(dg.id_geographie, -1) as id_geographie,
    coalesce(dc.id_client_sk, -1) as id_client_sk,
    coalesce(dcan.id_canal, -1) as id_canal,
    1 as nb_colis,
    l.est_livre,
    l.est_livre_a_temps,
    l.est_endommage,
    l.nb_echecs_livraison,
    l.delai_livraison_jours,
    l.etat_colis
from {{ ref('stg_livraisons') }} l
left join {{ ref('dim_transporteur') }} dt
    on dt.transporteur = l.transporteur
left join {{ ref('dim_geographie') }} dg
    on dg.ville = l.ville_livraison
left join {{ ref('dim_client') }} dc
    on dc.id_client = l.id_client
   and l.date_commande >= dc.date_debut
   and (dc.date_fin is null or l.date_commande <= dc.date_fin)
left join {{ ref('dim_canal') }} dcan
    on dcan.code_canal = l.canal
