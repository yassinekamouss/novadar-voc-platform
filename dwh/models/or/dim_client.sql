{{ config(post_hook="{{ cle_primaire('id_client_sk') }}") }}

select
    -1 as id_client_sk,
    'INCONNU'::text as id_client,
    'inconnu'::text as hash_identite_client,
    'Inconnu'::text as ville_client,
    'Inconnu'::text as region_client,
    date '1900-01-01' as date_creation,
    false as consentement_marketing,
    'Standard'::text as segment_fidelite,
    date '1900-01-01' as date_debut,
    null::date as date_fin,
    true as est_courant

union all

select
    cast(substr(s.id_client, 2) as int) * 100 + (extract(year from s.date_debut)::int % 100) as id_client_sk,
    s.id_client,
    c.hash_identite_client,
    c.ville as ville_client,
    coalesce(v.region, 'Inconnu') as region_client,
    c.date_creation,
    c.consentement_marketing,
    s.segment_fidelite,
    s.date_debut,
    s.date_fin,
    s.est_courant
from {{ ref('stg_segments_fidelite') }} s
inner join {{ ref('stg_clients') }} c
    on c.id_client = s.id_client
left join {{ ref('stg_ref_villes') }} v
    on v.ville = c.ville
