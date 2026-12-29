{{ config(post_hook="{{ cle_primaire('id_avis') }}") }}

select
    a.id_avis,
    a.id_commande,
    to_char(a.date_avis, 'YYYYMMDD')::int as id_date_avis,
    to_char(a.date_vente, 'YYYYMMDD')::int as id_date_vente,
    a.date_avis,
    a.date_vente,
    coalesce(dp.id_produit, -1) as id_produit,
    coalesce(dc.id_client_sk, -1) as id_client_sk,
    coalesce(dg.id_geographie, -1) as id_geographie,
    coalesce(dcan.id_canal, -1) as id_canal,
    coalesce(ds.id_source_avis, -1) as id_source_avis,
    a.sku,
    1 as nb_avis,
    a.note_sur_5,
    a.est_avis_negatif,
    a.est_avis_positif,
    a.a_texte,
    a.longueur_texte,
    a.est_converti_echelle_10,
    a.contient_pii_masquee,
    a.est_injection_suspecte,
    a.titre_masque,
    a.texte_masque
from {{ ref('stg_avis') }} a
left join {{ ref('dim_produit') }} dp
    on dp.sku = a.sku
   and a.date_vente >= dp.date_debut
   and (dp.date_fin is null or a.date_vente <= dp.date_fin)
left join {{ ref('dim_client') }} dc
    on dc.id_client = a.id_client
   and a.date_vente >= dc.date_debut
   and (dc.date_fin is null or a.date_vente <= dc.date_fin)
left join {{ ref('dim_geographie') }} dg
    on dg.ville = a.ville_effective
left join {{ ref('dim_canal') }} dcan
    on dcan.code_canal = a.canal
left join {{ ref('dim_source_avis') }} ds
    on ds.source_avis = a.source_avis
