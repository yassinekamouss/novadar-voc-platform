select
    id_client_maitre as id_client,
    hash_identite_client,
    ville,
    date_creation,
    consentement_marketing
from {{ ref('map_client_mdm') }}
where rang_identite = 1
