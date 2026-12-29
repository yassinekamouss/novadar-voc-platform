{{ config(post_hook="{{ cle_primaire('id_transporteur') }}") }}

select
    -1 as id_transporteur,
    'Aucun (Magasin)'::text as transporteur,
    'Retrait magasin'::text as zones_couvertes,
    '0'::text as delai_contractuel_texte

union all

select
    {{ cle_stable('transporteur') }} as id_transporteur,
    transporteur,
    zones_couvertes,
    delai_contractuel_texte
from {{ ref('stg_ref_transporteurs') }}
