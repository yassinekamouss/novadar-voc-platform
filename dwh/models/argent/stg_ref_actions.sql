select distinct
    trim(code_action) as code_action,
    trim(action) as libelle_action,
    replace(trim(cout_unitaire_dh), ',', '.')::numeric(12, 2) as cout_unitaire_dh,
    trim(unite) as unite_oeuvre,
    trim(capacite)::int as capacite_max,
    trim(effet_estime) as effet_estime
from {{ source('raw', 'ref_catalogue_actions') }}
