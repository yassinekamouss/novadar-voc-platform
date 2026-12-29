with bruts as (
    select distinct on (trim(id_retour))
        trim(id_retour) as id_retour,
        trim(id_commande) as id_commande,
        trim(num_ligne)::int as num_ligne,
        trim(sku) as sku_brut,
        replace(trim(quantite), ',', '.')::numeric::int as quantite_retournee,
        trim(date_retour)::date as date_retour,
        trim(motif) as motif_brut,
        replace(trim(montant), ',', '.')::numeric(12, 2) as montant_rembourse_dh
    from {{ source('raw', 'retours') }}
    order by trim(id_retour), _charge_le desc
),
enrichis as (
    select
        b.id_retour,
        b.id_commande,
        b.num_ligne,
        coalesce(ca.sku, b.sku_brut) as sku,
        b.motif_brut,
        cm.code_motif,
        b.quantite_retournee,
        b.date_retour,
        b.montant_rembourse_dh,
        v.date_commande as date_vente,
        v.id_client,
        v.canal,
        v.magasin,
        v.ville_livraison,
        v.ville_effective,
        v.quantite_vendue
    from bruts b
    left join {{ ref('stg_ref_correspondance_articles') }} ca
        on ca.ancien_code = b.sku_brut
    left join {{ ref('correspondance_motifs_retour') }} cm
        on cm.motif_brut = b.motif_brut
    left join {{ ref('stg_ventes') }} v
        on v.id_commande = b.id_commande
       and v.num_ligne = b.num_ligne
)
select
    id_retour,
    id_commande,
    num_ligne,
    sku,
    motif_brut,
    code_motif,
    quantite_retournee,
    case when code_motif = 'DEF' then quantite_retournee else 0 end as quantite_retournee_defaut,
    date_vente,
    date_retour,
    (date_retour - date_vente) as delai_retour_jours,
    montant_rembourse_dh,
    id_client,
    canal,
    magasin,
    ville_livraison,
    ville_effective
from enrichis
where date_vente is not null
  and code_motif is not null
  and quantite_retournee > 0
  and quantite_retournee <= quantite_vendue
