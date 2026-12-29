{{ config(post_hook="alter view {{ this }} set (security_barrier = true)") }}

with cmd_mois as (
    select
        dd.annee,
        dd.annee_mois,
        dg.region,
        count(distinct fv.id_commande)::int as nb_commandes
    from {{ ref('fait_vente') }} fv
    inner join {{ ref('dim_date') }} dd on dd.id_date = fv.id_date_commande
    inner join {{ ref('dim_geographie') }} dg on dg.id_geographie = fv.id_geographie
    where {{ filtre_region('dg.region') }}
    group by 1, 2, 3
),
tk_mois as (
    select
        dd.annee,
        dd.annee_mois,
        dg.region,
        count(*)::int as nb_tickets,
        max(ft.outil_source) as outil_source
    from {{ ref('fait_ticket') }} ft
    inner join {{ ref('dim_date') }} dd on dd.id_date = ft.id_date_ouverture
    inner join {{ ref('dim_geographie') }} dg on dg.id_geographie = ft.id_geographie
    where {{ filtre_region('dg.region') }}
    group by 1, 2, 3
)
select
    coalesce(c.annee, t.annee) as annee,
    coalesce(c.annee_mois, t.annee_mois) as annee_mois,
    coalesce(c.region, t.region) as region,
    coalesce(c.nb_commandes, 0) as nb_commandes,
    coalesce(t.nb_tickets, 0) as nb_tickets,
    coalesce(t.outil_source, 'helpdesk_v1') as outil_source
from cmd_mois c
full outer join tk_mois t
    on c.annee = t.annee
   and c.annee_mois = t.annee_mois
   and c.region = t.region
