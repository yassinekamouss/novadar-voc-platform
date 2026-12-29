with fiches_uniques as (
    select distinct on (trim(id_client))
        trim(id_client) as id_client_brut,
        lower(trim(email)) as email_normalise,
        regexp_replace(trim(telephone), '^\+212', '0') as tel_normalise,
        trim(ville) as ville,
        trim(date_creation)::date as date_creation,
        (lower(trim(consentement_marketing)) = 'true') as consentement_marketing
    from {{ source('raw', 'crm_clients') }}
    order by trim(id_client), _charge_le desc
),
classement as (
    select
        *,
        first_value(id_client_brut) over (
            partition by email_normalise
            order by date_creation asc, id_client_brut asc
        ) as id_client_maitre,
        row_number() over (
            partition by email_normalise
            order by date_creation asc, id_client_brut asc
        ) as rang_identite
    from fiches_uniques
)
select
    id_client_brut,
    id_client_maitre,
    rang_identite,
    encode(sha256(('novadar-loi-09-08|' || email_normalise)::bytea), 'hex') as hash_identite_client,
    encode(sha256(('novadar-tel-09-08|' || tel_normalise)::bytea), 'hex') as hash_tel_client,
    ville,
    date_creation,
    consentement_marketing
from classement
