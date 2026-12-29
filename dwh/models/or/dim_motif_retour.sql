{{ config(post_hook="{{ cle_primaire('id_motif') }}") }}

select
    -1 as id_motif,
    'INC'::text as code_motif,
    'Motif inconnu'::text as libelle_motif

union all

select
    {{ cle_stable('code_motif') }} as id_motif,
    code_motif,
    libelle_motif
from {{ ref('stg_ref_motifs_retour') }}
