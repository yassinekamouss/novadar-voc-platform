{{ config(post_hook="alter view {{ this }} set (security_barrier = true)") }}

select
    fn.id_reponse,
    fn.id_commande,
    fn.date_reponse,
    fn.date_commande,
    dd.annee,
    dd.semestre,
    dd.annee_semestre,
    dd.trimestre,
    dd.annee_mois,
    dd_cmd.annee as annee_commande,
    dd_cmd.semestre as semestre_commande,
    dg.region,
    fn.region_livraison,
    dcan.code_canal as canal,
    dc.segment_fidelite,
    dt.transporteur,
    fn.contient_vitalis_f07,
    fn.nb_reponses,
    fn.est_promoteur,
    fn.est_passif,
    fn.est_detracteur,
    fn.score_brut,
    fn.a_verbatim,
    fn.est_injection_suspecte,
    fn.verbatim_masque
from {{ ref('fait_reponse_nps') }} fn
inner join {{ ref('dim_date') }} dd on dd.id_date = fn.id_date_reponse
inner join {{ ref('dim_date') }} dd_cmd on dd_cmd.id_date = fn.id_date_commande
inner join {{ ref('dim_geographie') }} dg on dg.id_geographie = fn.id_geographie
inner join {{ ref('dim_canal') }} dcan on dcan.id_canal = fn.id_canal
inner join {{ ref('dim_client') }} dc on dc.id_client_sk = fn.id_client_sk
inner join {{ ref('dim_transporteur') }} dt on dt.id_transporteur = fn.id_transporteur
where {{ filtre_region('dg.region') }}
