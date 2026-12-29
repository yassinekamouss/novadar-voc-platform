with evenements_uniques as (
    select distinct on (trim(id_commande), trim(evenement), trim(horodatage))
        trim(id_commande) as id_commande,
        trim(transporteur) as transporteur,
        trim(evenement) as evenement,
        substr(trim(horodatage), 1, 19)::timestamp as ts_evenement,
        (trim(horodatage) ~ '([+-]\d{2}:\d{2}|Z)$') as avait_fuseau_horaire,
        trim(date_promise)::date as date_promise,
        nullif(trim(etat_colis), '') as etat_colis
    from {{ source('raw', 'livraisons') }}
    order by trim(id_commande), trim(evenement), trim(horodatage), _charge_le desc
),
commandes as (
    select distinct on (id_commande)
        id_commande,
        date_commande,
        id_client,
        canal,
        ville_livraison,
        ville_effective
    from {{ ref('stg_ventes') }}
    order by id_commande, num_ligne asc
),
agregat_colis as (
    select
        id_commande,
        max(transporteur) as transporteur,
        min(date_promise) as date_promise,
        min(ts_evenement) filter (where evenement = 'expedie') as ts_expedition,
        min(ts_evenement) filter (where evenement = 'livre') as ts_livraison,
        count(*) filter (where evenement = 'echec_livraison')::int as nb_echecs_livraison,
        coalesce(max(etat_colis) filter (where evenement = 'livre'), 'inconnu') as etat_colis
    from evenements_uniques
    group by id_commande
)
select
    a.id_commande,
    a.transporteur,
    c.date_commande,
    a.ts_expedition::date as date_expedition,
    a.date_promise,
    a.ts_livraison::date as date_livraison,
    c.id_client,
    c.canal,
    c.ville_livraison,
    c.ville_effective,
    a.etat_colis,
    a.nb_echecs_livraison,
    case when a.ts_livraison is not null then 1 else 0 end as est_livre,
    case
        when a.ts_livraison is not null and a.ts_livraison::date <= a.date_promise then 1
        else 0
    end as est_livre_a_temps,
    case when a.etat_colis = 'endommage' then 1 else 0 end as est_endommage,
    case
        when a.ts_livraison is not null and a.ts_expedition is not null
        then (a.ts_livraison::date - a.ts_expedition::date)
        else null
    end as delai_livraison_jours
from agregat_colis a
inner join commandes c
    on c.id_commande = a.id_commande
