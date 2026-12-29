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
)
select
    b.*,
    case
        when v.id_commande is null then 'vente_origine_introuvable'
        when cm.code_motif is null then 'motif_inconnu'
        when b.quantite_retournee <= 0 or b.quantite_retournee > v.quantite_vendue then 'quantite_invalide'
        else 'autre'
    end as motif_anomalie
from bruts b
left join {{ ref('correspondance_motifs_retour') }} cm
    on cm.motif_brut = b.motif_brut
left join {{ ref('stg_ventes') }} v
    on v.id_commande = b.id_commande
   and v.num_ligne = b.num_ligne
where v.id_commande is null
   or cm.code_motif is null
   or b.quantite_retournee <= 0
   or b.quantite_retournee > v.quantite_vendue
