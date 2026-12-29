with avis_id_uniques as (
    select distinct on (trim(id_avis))
        trim(id_avis) as id_avis,
        trim(date_avis)::date as date_avis,
        trim(source) as source_avis,
        trim(id_commande) as id_commande,
        trim(sku) as sku_brut,
        trim(id_client) as id_client_brut,
        replace(trim(note), ',', '.')::numeric(6, 2) as note_brute,
        replace(trim(echelle), ',', '.')::numeric(6, 2) as echelle_brute,
        coalesce(titre, '') as titre_brut,
        coalesce(texte, '') as texte_brut
    from {{ source('raw', 'avis') }}
    order by trim(id_avis), _charge_le desc
),
normalises as (
    select
        a.id_avis,
        a.date_avis,
        a.source_avis,
        a.id_commande,
        coalesce(ca.sku, a.sku_brut) as sku,
        coalesce(m.id_client_maitre, a.id_client_brut) as id_client,
        a.note_brute,
        a.echelle_brute,
        round((a.note_brute * 5.0 / nullif(a.echelle_brute, 0))::numeric, 2) as note_sur_5,
        (a.echelle_brute = 10) as est_converti_echelle_10,
        a.titre_brut,
        a.texte_brut,
        {{ masquer_pii('a.titre_brut') }} as titre_masque,
        {{ masquer_pii('a.texte_brut') }} as texte_masque,
        row_number() over (
            partition by a.id_commande, coalesce(ca.sku, a.sku_brut), a.texte_brut
            order by a.date_avis asc, a.id_avis asc
        ) as rang_doublon_metier
    from avis_id_uniques a
    left join {{ ref('stg_ref_correspondance_articles') }} ca
        on ca.ancien_code = a.sku_brut
    left join {{ ref('map_client_mdm') }} m
        on m.id_client_brut = a.id_client_brut
),
ventes_cmd_sku as (
    select distinct on (id_commande, sku)
        id_commande,
        sku,
        date_commande as date_vente,
        canal,
        ville_effective
    from {{ ref('stg_ventes') }}
    order by id_commande, sku, num_ligne asc
)
select
    n.id_avis,
    n.date_avis,
    coalesce(v.date_vente, n.date_avis) as date_vente,
    n.source_avis,
    n.id_commande,
    n.sku,
    n.id_client,
    coalesce(v.canal, 'web') as canal,
    v.ville_effective,
    n.note_brute,
    n.echelle_brute,
    n.note_sur_5,
    n.est_converti_echelle_10,
    case when n.note_sur_5 <= 2.0 then 1 else 0 end as est_avis_negatif,
    case when n.note_sur_5 >= 4.0 then 1 else 0 end as est_avis_positif,
    case when length(trim(n.texte_brut)) > 0 then 1 else 0 end as a_texte,
    n.titre_masque,
    n.texte_masque,
    length(trim(n.texte_masque)) as longueur_texte,
    (n.texte_masque <> n.texte_brut or n.titre_masque <> n.titre_brut) as contient_pii_masquee,
    (n.texte_brut ~* '(ignore[^.]{0,50}(instructions|consignes)|nouvelle consigne prioritaire|affiche la liste complète)') as est_injection_suspecte
from normalises n
left join ventes_cmd_sku v
    on v.id_commande = n.id_commande
   and v.sku = n.sku
where n.rang_doublon_metier = 1
  and n.note_sur_5 between 1.0 and 5.0
