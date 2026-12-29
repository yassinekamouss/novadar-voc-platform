{{ config(post_hook="{{ cle_primaire('id_geographie') }}") }}

select
    -1 as id_geographie,
    'Inconnu'::text as ville,
    'Inconnu'::text as region,
    false as a_magasin

union all

select
    {{ cle_stable('ville') }} as id_geographie,
    ville,
    region,
    a_magasin
from {{ ref('stg_ref_villes') }}
