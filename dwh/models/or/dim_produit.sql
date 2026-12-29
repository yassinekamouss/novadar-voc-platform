{{ config(post_hook="{{ cle_primaire('id_produit') }}") }}

select
    -1 as id_produit,
    'INCONNU'::text as sku,
    'INCONNU'::text as ancien_code,
    'Produit inconnu'::text as libelle,
    'Inconnu'::text as categorie,
    'Inconnu'::text as sous_categorie,
    'Inconnu'::text as marque,
    'Autres produits'::text as groupe_produit,
    'INC'::text as code_fournisseur,
    'Inconnu'::text as raison_sociale_fournisseur,
    'Inconnu'::text as pays_fournisseur,
    0::numeric(10, 2) as prix_catalogue_dh,
    date '1900-01-01' as date_debut,
    null::date as date_fin,
    true as est_courant

union all

select
    {{ cle_stable("p.sku || '|' || p.date_debut::text") }} as id_produit,
    p.sku,
    p.ancien_code,
    p.libelle,
    p.categorie,
    p.sous_categorie,
    p.marque,
    case
        when p.sku in ('PEM-BLD-600', 'PEM-BLD-800', 'PEM-HAC-300') then 'Gamme Vitalis'
        else 'Autres produits'
    end as groupe_produit,
    p.code_fournisseur,
    coalesce(f.raison_sociale, p.code_fournisseur) as raison_sociale_fournisseur,
    coalesce(f.pays, 'Inconnu') as pays_fournisseur,
    p.prix_catalogue_dh,
    p.date_debut,
    p.date_fin,
    p.est_courant
from {{ ref('stg_ref_produits') }} p
left join {{ ref('stg_ref_fournisseurs') }} f
    on f.code_fournisseur = p.code_fournisseur
