{{ config(post_hook=[
    "{{ cle_primaire('id_retour') }}",
    "CREATE INDEX IF NOT EXISTS idx_{{ this.identifier }}_cmd_lig ON {{ this }} (id_commande, num_ligne)",
    "CREATE INDEX IF NOT EXISTS idx_{{ this.identifier }}_prod_vente ON {{ this }} (id_produit, id_date_vente)"
]) }}

select
    r.id_retour,
    r.id_commande,
    r.num_ligne,
    to_char(r.date_vente, 'YYYYMMDD')::int as id_date_vente,
    to_char(r.date_retour, 'YYYYMMDD')::int as id_date_retour,
    r.date_vente,
    r.date_retour,
    -- Rattachement SCD 2 à la version du fournisseur et du client en vigueur à la DATE DE VENTE
    coalesce(dp.id_produit, -1) as id_produit,
    coalesce(dc.id_client_sk, -1) as id_client_sk,
    coalesce(dg.id_geographie, -1) as id_geographie,
    coalesce(dcan.id_canal, -1) as id_canal,
    coalesce(dm.id_motif, -1) as id_motif,
    r.sku,
    r.quantite_retournee,
    r.quantite_retournee_defaut,
    r.montant_rembourse_dh,
    r.delai_retour_jours
from {{ ref('stg_retours') }} r
left join {{ ref('dim_produit') }} dp
    on dp.sku = r.sku
   and r.date_vente >= dp.date_debut
   and (dp.date_fin is null or r.date_vente <= dp.date_fin)
left join {{ ref('dim_client') }} dc
    on dc.id_client = r.id_client
   and r.date_vente >= dc.date_debut
   and (dc.date_fin is null or r.date_vente <= dc.date_fin)
left join {{ ref('dim_geographie') }} dg
    on dg.ville = r.ville_effective
left join {{ ref('dim_canal') }} dcan
    on dcan.code_canal = r.canal
left join {{ ref('dim_motif_retour') }} dm
    on dm.code_motif = r.code_motif
