{{ config(post_hook="{{ cle_primaire('id_reponse') }}") }}

select
    n.id_reponse,
    n.id_commande,
    to_char(n.date_reponse, 'YYYYMMDD')::int as id_date_reponse,
    to_char(n.date_commande, 'YYYYMMDD')::int as id_date_commande,
    n.date_reponse,
    n.date_commande,
    coalesce(dc.id_client_sk, -1) as id_client_sk,
    coalesce(dg.id_geographie, -1) as id_geographie,
    coalesce(dcan.id_canal, -1) as id_canal,
    coalesce(dt.id_transporteur, -1) as id_transporteur,
    case
        when n.ville_livraison is null or n.canal = 'magasin' then 'Magasin'
        else coalesce(dg_liv.region, 'Magasin')
    end as region_livraison,
    n.contient_vitalis_f07,
    1 as nb_reponses,
    n.est_promoteur,
    n.est_passif,
    n.est_detracteur,
    n.score_brut,
    n.a_verbatim,
    n.contient_pii_masquee,
    n.est_injection_suspecte,
    n.verbatim_masque
from {{ ref('stg_nps') }} n
left join {{ ref('dim_client') }} dc
    on dc.id_client = n.id_client
   and n.date_commande >= dc.date_debut
   and (dc.date_fin is null or n.date_commande <= dc.date_fin)
left join {{ ref('dim_geographie') }} dg
    on dg.ville = n.ville_effective
left join {{ ref('dim_geographie') }} dg_liv
    on dg_liv.ville = n.ville_livraison
left join {{ ref('dim_canal') }} dcan
    on dcan.code_canal = n.canal
left join {{ ref('dim_transporteur') }} dt
    on dt.transporteur = n.transporteur
