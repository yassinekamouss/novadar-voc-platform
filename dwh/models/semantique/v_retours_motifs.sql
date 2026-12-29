{{ config(post_hook="alter view {{ this }} set (security_barrier = true)") }}

select
    fr.id_retour,
    fr.id_commande,
    fr.num_ligne,
    fr.date_vente,
    fr.date_retour,
    dd_v.annee as annee_vente,
    dd_v.annee_mois as annee_mois_vente,
    dd_r.annee as annee_retour,
    dd_r.annee_mois as annee_mois_retour,
    dp.sku,
    dp.libelle as libelle_produit,
    dp.categorie,
    dp.sous_categorie,
    dp.groupe_produit,
    dp.code_fournisseur,
    dm.code_motif,
    dm.libelle_motif,
    dg.region,
    dg.ville,
    dcan.code_canal as canal,
    fr.quantite_retournee as unites_retournees,
    fr.quantite_retournee_defaut as unites_retournees_defaut,
    fr.montant_rembourse_dh,
    fr.delai_retour_jours
from {{ ref('fait_retour') }} fr
inner join {{ ref('dim_date') }} dd_v on dd_v.id_date = fr.id_date_vente
inner join {{ ref('dim_date') }} dd_r on dd_r.id_date = fr.id_date_retour
inner join {{ ref('dim_produit') }} dp on dp.id_produit = fr.id_produit
inner join {{ ref('dim_motif_retour') }} dm on dm.id_motif = fr.id_motif
inner join {{ ref('dim_geographie') }} dg on dg.id_geographie = fr.id_geographie
inner join {{ ref('dim_canal') }} dcan on dcan.id_canal = fr.id_canal
where {{ filtre_region('dg.region') }}
