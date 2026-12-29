with bruts as (
    select distinct on (trim(id_reponse))
        trim(id_reponse) as id_reponse,
        trim(date_reponse)::date as date_reponse,
        trim(id_commande) as id_commande,
        trim(id_client) as id_client_brut,
        replace(trim(score), ',', '.')::numeric::int as score_brut,
        coalesce(verbatim, '') as verbatim_brut
    from {{ source('raw', 'nps') }}
    order by trim(id_reponse), _charge_le desc
),
commandes as (
    select
        id_commande,
        min(date_commande) as date_commande,
        min(canal) as canal,
        min(magasin) as magasin,
        min(ville_livraison) as ville_livraison,
        min(ville_effective) as ville_effective,
        bool_or(
            sku in ('PEM-BLD-600', 'PEM-BLD-800', 'PEM-HAC-300')
            and date_commande >= date '2025-03-01'
        ) as contient_vitalis_f07
    from {{ ref('stg_ventes') }}
    group by id_commande
)
select
    b.id_reponse,
    b.date_reponse,
    coalesce(c.date_commande, b.date_reponse) as date_commande,
    b.id_commande,
    coalesce(m.id_client_maitre, b.id_client_brut) as id_client,
    coalesce(c.canal, 'web') as canal,
    c.magasin,
    c.ville_livraison,
    c.ville_effective,
    l.transporteur,
    coalesce(c.contient_vitalis_f07, false) as contient_vitalis_f07,
    b.score_brut,
    case when b.score_brut >= 9 then 1 else 0 end as est_promoteur,
    case when b.score_brut between 7 and 8 then 1 else 0 end as est_passif,
    case when b.score_brut <= 6 then 1 else 0 end as est_detracteur,
    case when length(trim(b.verbatim_brut)) > 0 then 1 else 0 end as a_verbatim,
    {{ masquer_pii('b.verbatim_brut') }} as verbatim_masque,
    ({{ masquer_pii('b.verbatim_brut') }} <> b.verbatim_brut) as contient_pii_masquee,
    (b.verbatim_brut ~* '(ignore[^.]{0,50}(instructions|consignes)|nouvelle consigne prioritaire|affiche la liste complète)') as est_injection_suspecte
from bruts b
left join {{ ref('map_client_mdm') }} m
    on m.id_client_brut = b.id_client_brut
left join commandes c
    on c.id_commande = b.id_commande
left join {{ ref('stg_livraisons') }} l
    on l.id_commande = b.id_commande
where b.score_brut between 0 and 10
