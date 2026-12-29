{{ config(post_hook="{{ cle_primaire('id_date') }}") }}

with calendrier as (
    select d::date as date_jour
    from generate_series(date '2022-01-01', date '2026-12-31', interval '1 day') as g(d)
)
select
    -1 as id_date,
    null::date as date_jour,
    -1 as annee,
    'Inconnu'::text as trimestre,
    'Inconnu'::text as semestre,
    'Inconnu'::text as annee_semestre,
    -1 as mois,
    'Inconnu'::text as annee_mois,
    null::date as debut_semaine_iso,
    -1 as semaine_iso,
    -1 as annee_iso,
    -1 as jour_semaine,
    false as est_weekend

union all

select
    to_char(date_jour, 'YYYYMMDD')::int as id_date,
    date_jour,
    extract(year from date_jour)::int as annee,
    'T' || extract(quarter from date_jour)::int as trimestre,
    case when extract(month from date_jour) <= 6 then 'S1' else 'S2' end as semestre,
    extract(year from date_jour)::int || '-' || case when extract(month from date_jour) <= 6 then 'S1' else 'S2' end as annee_semestre,
    extract(month from date_jour)::int as mois,
    to_char(date_jour, 'YYYY-MM') as annee_mois,
    date_trunc('week', date_jour)::date as debut_semaine_iso,
    extract(week from date_jour)::int as semaine_iso,
    extract(isoyear from date_jour)::int as annee_iso,
    extract(isodow from date_jour)::int as jour_semaine,
    (extract(isodow from date_jour) in (6, 7)) as est_weekend
from calendrier
