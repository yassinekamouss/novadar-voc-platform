with bruts as (
    select distinct on (trim(id_ticket))
        trim(id_ticket) as id_ticket,
        trim(date_ouverture) as date_ouverture_brute,
        nullif(trim(date_cloture), '') as date_cloture_brute,
        trim(id_client) as id_client_brut,
        trim(id_commande) as id_commande,
        lower(trim(canal)) as canal_ticket,
        trim(categorie) as categorie_brute,
        lower(trim(priorite)) as priorite,
        coalesce(description, '') as description_brute,
        nullif(replace(trim(satisfaction), ',', '.'), '') as satisfaction_brute,
        coalesce(nullif(trim(outil_source), ''), 'helpdesk_v1') as outil_source
    from {{ source('raw', 'tickets') }}
    order by trim(id_ticket), _charge_le desc
),
horodates as (
    select
        b.*,
        case
            when b.date_ouverture_brute like '%T%'
                then to_timestamp(substr(b.date_ouverture_brute, 1, 19), 'YYYY-MM-DD"T"HH24:MI:SS')
            else to_timestamp(b.date_ouverture_brute, 'DD/MM/YYYY HH24:MI')
        end as ts_ouverture,
        case
            when b.date_cloture_brute is null then null
            when b.date_cloture_brute like '%T%'
                then to_timestamp(substr(b.date_cloture_brute, 1, 19), 'YYYY-MM-DD"T"HH24:MI:SS')
            else to_timestamp(b.date_cloture_brute, 'DD/MM/YYYY HH24:MI')
        end as ts_cloture
    from bruts b
),
commandes as (
    select distinct on (id_commande)
        id_commande,
        date_commande,
        canal as canal_commande,
        ville_effective
    from {{ ref('stg_ventes') }}
    order by id_commande, num_ligne asc
)
select
    h.id_ticket,
    h.ts_ouverture,
    h.ts_ouverture::date as date_ouverture,
    h.ts_cloture,
    h.ts_cloture::date as date_cloture,
    coalesce(m.id_client_maitre, h.id_client_brut) as id_client,
    h.id_commande,
    c.date_commande,
    coalesce(c.canal_commande, 'web') as canal_commande,
    c.ville_effective,
    h.canal_ticket,
    h.categorie_brute,
    coalesce(cat.code_categorie, 'AUT') as code_categorie,
    coalesce(cat.libelle_categorie, 'Autre demande') as libelle_categorie,
    h.priorite,
    h.outil_source,
    case when h.ts_cloture is not null then 1 else 0 end as est_cloture,
    case
        when h.ts_cloture is not null
        then round((extract(epoch from (h.ts_cloture - h.ts_ouverture)) / 3600.0)::numeric, 2)
        else null
    end as delai_resolution_heures,
    h.satisfaction_brute::numeric::int as satisfaction_csat,
    case when h.satisfaction_brute is not null then 1 else 0 end as a_note_csat,
    case
        when h.satisfaction_brute is not null and h.satisfaction_brute::numeric >= 4 then 1
        else 0
    end as est_satisfait_csat,
    {{ masquer_pii('h.description_brute') }} as description_masquee,
    length(trim({{ masquer_pii('h.description_brute') }})) as longueur_description,
    ({{ masquer_pii('h.description_brute') }} <> h.description_brute) as contient_pii_masquee,
    (h.description_brute ~* '(ignore[^.]{0,50}(instructions|consignes)|nouvelle consigne prioritaire|affiche la liste complète)') as est_injection_suspecte
from horodates h
left join {{ ref('map_client_mdm') }} m
    on m.id_client_brut = h.id_client_brut
left join {{ ref('correspondance_categories_ticket') }} cat
    on cat.categorie_brute = h.categorie_brute
left join commandes c
    on c.id_commande = h.id_commande
