select distinct
    trim(code_fournisseur) as code_fournisseur,
    trim(raison_sociale) as raison_sociale,
    trim(pays) as pays
from {{ source('raw', 'ref_fournisseurs') }}
