select distinct
    trim(transporteur) as transporteur,
    trim(zones) as zones_couvertes,
    trim(delai_contractuel_j) as delai_contractuel_texte
from {{ source('raw', 'ref_transporteurs') }}
