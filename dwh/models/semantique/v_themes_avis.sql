{{ config(post_hook="alter view {{ this }} set (security_barrier = true)") }}

select
    fa.id_avis,
    fa.id_commande,
    fa.date_avis,
    dd.annee,
    dd.annee_mois,
    dd.debut_semaine_iso,
    dp.sku,
    dp.libelle as libelle_produit,
    dp.categorie,
    dp.sous_categorie,
    dp.groupe_produit,
    dp.code_fournisseur,
    dg.region,
    dcan.code_canal as canal,
    ds.source_avis,
    dth.code_theme,
    dth.famille_theme,
    dth.libelle_theme,
    p.probabilite,
    p.nb_themes_verbatim,
    p.poids,
    (fa.est_avis_negatif * p.poids)::numeric(8, 4) as poids_avis_negatif,
    fa.est_avis_negatif as presence_avis_negatif,
    fa.note_sur_5,
    p.termes_contributifs,
    p.version_modele,
    fa.est_injection_suspecte,
    fa.texte_masque
from {{ ref('fait_avis') }} fa
inner join {{ ref('pont_verbatim_theme') }} p
    on p.id_verbatim = fa.id_avis
   and p.type_source = 'avis'
inner join {{ ref('dim_theme') }} dth on dth.id_theme = p.id_theme
inner join {{ ref('dim_date') }} dd on dd.id_date = fa.id_date_avis
inner join {{ ref('dim_produit') }} dp on dp.id_produit = fa.id_produit
inner join {{ ref('dim_geographie') }} dg on dg.id_geographie = fa.id_geographie
inner join {{ ref('dim_canal') }} dcan on dcan.id_canal = fa.id_canal
inner join {{ ref('dim_source_avis') }} ds on ds.id_source_avis = fa.id_source_avis
where {{ filtre_region('dg.region') }}
