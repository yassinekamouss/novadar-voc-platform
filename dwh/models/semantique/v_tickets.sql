{{ config(post_hook="alter view {{ this }} set (security_barrier = true)") }}

select
    ft.id_ticket,
    ft.id_commande,
    ft.ts_ouverture,
    ft.ts_cloture,
    ft.date_ouverture,
    ft.date_cloture,
    dd.annee,
    dd.trimestre,
    dd.annee_mois,
    dd.debut_semaine_iso,
    dg.region,
    dg.ville,
    dcan.code_canal as canal_commande,
    ft.canal_ticket,
    ft.code_categorie,
    ft.libelle_categorie,
    ft.priorite,
    ft.outil_source,
    ft.nb_tickets,
    ft.est_cloture,
    ft.delai_resolution_heures,
    ft.satisfaction_csat,
    ft.a_note_csat,
    ft.est_satisfait_csat,
    ft.longueur_description,
    ft.est_injection_suspecte,
    ft.description_masquee
from {{ ref('fait_ticket') }} ft
inner join {{ ref('dim_date') }} dd on dd.id_date = ft.id_date_ouverture
inner join {{ ref('dim_geographie') }} dg on dg.id_geographie = ft.id_geographie
inner join {{ ref('dim_canal') }} dcan on dcan.id_canal = ft.id_canal
where {{ filtre_region('dg.region') }}
