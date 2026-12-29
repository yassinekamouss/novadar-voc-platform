with segments_bruts as (
    select
        coalesce(m.id_client_maitre, trim(s.id_client)) as id_client,
        trim(s.date_effet)::date as date_effet,
        trim(s.segment) as segment,
        case trim(s.segment)
            when 'Or' then 3
            when 'Argent' then 2
            else 1
        end as rang_segment
    from {{ source('raw', 'crm_segments_fidelite') }} s
    left join {{ ref('map_client_mdm') }} m
        on m.id_client_brut = trim(s.id_client)
),
segments_annuels as (
    select distinct on (id_client, date_effet)
        id_client,
        date_effet,
        segment
    from segments_bruts
    order by id_client, date_effet, rang_segment desc
),
grille as (
    select
        c.id_client,
        d.date_effet,
        coalesce(sa.segment, 'Standard') as segment
    from {{ ref('stg_clients') }} c
    cross join (
        values
            (date '2022-01-01'),
            (date '2023-01-01'),
            (date '2024-01-01'),
            (date '2025-01-01'),
            (date '2026-01-01')
    ) as d(date_effet)
    left join segments_annuels sa
        on sa.id_client = c.id_client
       and sa.date_effet = d.date_effet
),
changements as (
    select
        id_client,
        date_effet,
        segment,
        case
            when lag(segment) over (partition by id_client order by date_effet) = segment then 0
            else 1
        end as est_nouveau_segment
    from grille
),
ilots as (
    select
        id_client,
        date_effet,
        segment,
        sum(est_nouveau_segment) over (
            partition by id_client
            order by date_effet
            rows between unbounded preceding and current row
        ) as id_ilot
    from changements
),
versions as (
    select
        id_client,
        segment as segment_fidelite,
        min(date_effet) as date_debut
    from ilots
    group by id_client, id_ilot, segment
)
select
    id_client,
    segment_fidelite,
    date_debut,
    (lead(date_debut) over (partition by id_client order by date_debut) - interval '1 day')::date as date_fin,
    (lead(date_debut) over (partition by id_client order by date_debut) is null) as est_courant
from versions
