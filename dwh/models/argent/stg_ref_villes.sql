select distinct
    trim(ville) as ville,
    trim(region) as region,
    (lower(trim(magasin)) = 'oui') as a_magasin
from {{ source('raw', 'ref_villes') }}
