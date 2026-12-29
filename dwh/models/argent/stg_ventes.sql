with bruts as (
    select distinct on (trim(id_commande), trim(num_ligne)::int)
        trim(id_commande) as id_commande,
        trim(num_ligne)::int as num_ligne,
        trim(date_commande)::date as date_commande,
        trim(id_client) as id_client_brut,
        lower(trim(canal)) as canal,
        nullif(trim(magasin), '') as magasin,
        nullif(trim(ville_livraison), '') as ville_livraison,
        trim(sku) as sku_brut,
        replace(trim(quantite), ',', '.')::numeric::int as quantite_vendue,
        replace(trim(prix_unitaire), ',', '.')::numeric(12, 2) as prix_unitaire_dh,
        replace(trim(remise_pct), ',', '.')::numeric(5, 2) as remise_pct
    from {{ source('raw', 'ventes') }}
    order by trim(id_commande), trim(num_ligne)::int, _charge_le desc
)
select
    b.id_commande,
    b.num_ligne,
    b.date_commande,
    coalesce(m.id_client_maitre, b.id_client_brut) as id_client,
    b.canal,
    b.magasin,
    b.ville_livraison,
    coalesce(b.ville_livraison, b.magasin) as ville_effective,
    coalesce(ca.sku, b.sku_brut) as sku,
    (ca.sku is not null) as est_ancien_code_article,
    b.quantite_vendue,
    b.prix_unitaire_dh,
    b.remise_pct,
    round(b.quantite_vendue * b.prix_unitaire_dh, 2) as montant_brut_dh,
    round(b.quantite_vendue * b.prix_unitaire_dh * (b.remise_pct / 100.0), 2) as montant_remise_dh,
    round(b.quantite_vendue * b.prix_unitaire_dh * (1.0 - b.remise_pct / 100.0), 2) as montant_net_dh
from bruts b
left join {{ ref('stg_ref_correspondance_articles') }} ca
    on ca.ancien_code = b.sku_brut
left join {{ ref('map_client_mdm') }} m
    on m.id_client_brut = b.id_client_brut
