{{ config(post_hook="alter view {{ this }} set (security_barrier = true)") }}

with retours_par_ligne as (
    select
        id_commande,
        num_ligne,
        sum(quantite_retournee)::int as unites_retournees,
        sum(quantite_retournee_defaut)::int as unites_retournees_defaut,
        sum(montant_rembourse_dh)::numeric(14, 2) as montant_rembourse_cohort_dh
    from {{ ref('fait_retour') }}
    group by id_commande, num_ligne
)
select
    fv.id_commande,
    fv.num_ligne,
    fv.date_commande,
    dd.annee,
    dd.trimestre,
    dd.semestre,
    dd.annee_semestre,
    dd.mois,
    dd.annee_mois,
    dd.debut_semaine_iso,
    dp.id_produit,
    dp.sku,
    dp.libelle as libelle_produit,
    dp.categorie,
    dp.sous_categorie,
    dp.marque,
    dp.groupe_produit,
    dp.code_fournisseur,
    dp.raison_sociale_fournisseur,
    dp.est_courant as est_fournisseur_courant,
    dg.region,
    dg.ville,
    dcan.code_canal as canal,
    dcan.libelle_canal,
    dc.segment_fidelite,
    fv.quantite_vendue as unites_vendues,
    fv.montant_brut_dh,
    fv.montant_remise_dh,
    fv.montant_net_dh,
    coalesce(rl.unites_retournees, 0) as unites_retournees,
    coalesce(rl.unites_retournees_defaut, 0) as unites_retournees_defaut,
    coalesce(rl.montant_rembourse_cohort_dh, 0::numeric(14, 2)) as montant_rembourse_cohort_dh
from {{ ref('fait_vente') }} fv
inner join {{ ref('dim_date') }} dd on dd.id_date = fv.id_date_commande
inner join {{ ref('dim_produit') }} dp on dp.id_produit = fv.id_produit
inner join {{ ref('dim_geographie') }} dg on dg.id_geographie = fv.id_geographie
inner join {{ ref('dim_canal') }} dcan on dcan.id_canal = fv.id_canal
inner join {{ ref('dim_client') }} dc on dc.id_client_sk = fv.id_client_sk
left join retours_par_ligne rl
    on rl.id_commande = fv.id_commande
   and rl.num_ligne = fv.num_ligne
where {{ filtre_region('dg.region') }}
