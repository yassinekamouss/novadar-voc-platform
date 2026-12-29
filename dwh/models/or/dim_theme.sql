{{ config(post_hook="{{ cle_primaire('id_theme') }}") }}

select
    -1 as id_theme,
    'INCONNU'::text as code_theme,
    'INC'::text as famille_theme,
    'Non classé / Sans texte'::text as libelle_theme

union all

select
    {{ cle_stable('code_theme') }} as id_theme,
    code_theme,
    famille_theme,
    libelle_theme
from {{ ref('stg_ref_themes') }}
