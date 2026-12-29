select
    id_client_brut as id_client_rejete,
    id_client_maitre,
    hash_identite_client,
    ville,
    date_creation,
    'doublon_mdm_email_telephone_normalise'::text as motif_anomalie
from {{ ref('map_client_mdm') }}
where rang_identite > 1
