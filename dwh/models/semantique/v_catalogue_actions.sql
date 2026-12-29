select
    code_action,
    libelle_action,
    cout_unitaire_dh,
    unite_oeuvre,
    capacite_max,
    effet_estime
from {{ ref('stg_ref_actions') }}
