with avis_id_uniques as (
    select distinct on (trim(id_avis))
        trim(id_avis) as id_avis,
        trim(date_avis)::date as date_avis,
        trim(source) as source_avis,
        trim(id_commande) as id_commande,
        trim(sku) as sku_brut,
        replace(trim(note), ',', '.')::numeric(6, 2) as note_brute,
        replace(trim(echelle), ',', '.')::numeric(6, 2) as echelle_brute,
        coalesce(texte, '') as texte_brut
    from {{ source('raw', 'avis') }}
    order by trim(id_avis), _charge_le desc
),
classes as (
    select
        a.id_avis,
        a.date_avis,
        a.source_avis,
        a.id_commande,
        coalesce(ca.sku, a.sku_brut) as sku,
        a.note_brute,
        a.echelle_brute,
        round((a.note_brute * 5.0 / nullif(a.echelle_brute, 0))::numeric, 2) as note_sur_5,
        {{ masquer_pii('a.texte_brut') }} as texte_masque,
        row_number() over (
            partition by a.id_commande, coalesce(ca.sku, a.sku_brut), a.texte_brut
            order by a.date_avis asc, a.id_avis asc
        ) as rang_doublon_metier
    from avis_id_uniques a
    left join {{ ref('stg_ref_correspondance_articles') }} ca
        on ca.ancien_code = a.sku_brut
)
select
    id_avis,
    date_avis,
    source_avis,
    id_commande,
    sku,
    note_brute,
    echelle_brute,
    note_sur_5,
    texte_masque,
    case
        when rang_doublon_metier > 1 then 'doublon_commande_sku_texte'
        when note_sur_5 is null or note_sur_5 < 1.0 or note_sur_5 > 5.0 then 'note_hors_bornes_1_5'
        else 'autre'
    end as motif_anomalie
from classes
where rang_doublon_metier > 1
   or note_sur_5 is null
   or note_sur_5 < 1.0
   or note_sur_5 > 5.0
