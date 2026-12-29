select distinct
    trim(ancien_code) as ancien_code,
    trim(sku) as sku
from {{ source('raw', 'ref_correspondance_articles') }}
