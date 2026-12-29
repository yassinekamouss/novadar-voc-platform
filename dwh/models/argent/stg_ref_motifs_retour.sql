select distinct
    trim(code_motif) as code_motif,
    trim(libelle) as libelle_motif
from {{ source('raw', 'ref_motifs_retour') }}
