{{
    config(
        materialized='incremental',
        unique_key=['id_commande', 'num_ligne'],
        incremental_strategy='merge',
        post_hook=[
            "{{ cle_primaire('id_commande, num_ligne') }}",
            "CREATE INDEX IF NOT EXISTS idx_{{ this.identifier }}_prod_date ON {{ this }} (id_produit, id_date_commande)",
            "CREATE INDEX IF NOT EXISTS idx_{{ this.identifier }}_geo ON {{ this }} (id_geographie)"
        ]
    )
}}

select
    v.id_commande,
    v.num_ligne,
    to_char(v.date_commande, 'YYYYMMDD')::int as id_date_commande,
    v.date_commande,
    coalesce(dp.id_produit, -1) as id_produit,
    coalesce(dc.id_client_sk, -1) as id_client_sk,
    coalesce(dg.id_geographie, -1) as id_geographie,
    coalesce(dcan.id_canal, -1) as id_canal,
    v.sku,
    v.quantite_vendue,
    v.prix_unitaire_dh,
    v.remise_pct,
    v.montant_brut_dh,
    v.montant_remise_dh,
    v.montant_net_dh
from {{ ref('stg_ventes') }} v
left join {{ ref('dim_produit') }} dp
    on dp.sku = v.sku
   and v.date_commande >= dp.date_debut
   and (dp.date_fin is null or v.date_commande <= dp.date_fin)
left join {{ ref('dim_client') }} dc
    on dc.id_client = v.id_client
   and v.date_commande >= dc.date_debut
   and (dc.date_fin is null or v.date_commande <= dc.date_fin)
left join {{ ref('dim_geographie') }} dg
    on dg.ville = v.ville_effective
left join {{ ref('dim_canal') }} dcan
    on dcan.code_canal = v.canal
{% if is_incremental() %}
where v.date_commande >= (select coalesce(max(date_commande) - interval '7 days', date '2022-01-01') from {{ this }})
{% endif %}
