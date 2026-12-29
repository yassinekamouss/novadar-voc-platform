{{ config(post_hook="{{ cle_primaire('id_ticket') }}") }}

select
    t.id_ticket,
    t.id_commande,
    to_char(t.date_ouverture, 'YYYYMMDD')::int as id_date_ouverture,
    coalesce(to_char(t.date_cloture, 'YYYYMMDD')::int, -1) as id_date_cloture,
    t.ts_ouverture,
    t.ts_cloture,
    t.date_ouverture,
    t.date_cloture,
    coalesce(dc.id_client_sk, -1) as id_client_sk,
    coalesce(dg.id_geographie, -1) as id_geographie,
    coalesce(dcan.id_canal, -1) as id_canal,
    t.canal_ticket,
    t.code_categorie,
    t.libelle_categorie,
    t.priorite,
    t.outil_source,
    1 as nb_tickets,
    t.est_cloture,
    t.delai_resolution_heures,
    t.satisfaction_csat,
    t.a_note_csat,
    t.est_satisfait_csat,
    t.longueur_description,
    t.contient_pii_masquee,
    t.est_injection_suspecte,
    t.description_masquee
from {{ ref('stg_tickets') }} t
left join {{ ref('dim_client') }} dc
    on dc.id_client = t.id_client
   and coalesce(t.date_commande, t.date_ouverture) >= dc.date_debut
   and (dc.date_fin is null or coalesce(t.date_commande, t.date_ouverture) <= dc.date_fin)
left join {{ ref('dim_geographie') }} dg
    on dg.ville = t.ville_effective
left join {{ ref('dim_canal') }} dcan
    on dcan.code_canal = t.canal_commande
