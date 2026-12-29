with bruts as (
    select distinct
        trim(sku) as sku,
        trim(ancien_code) as ancien_code,
        trim(libelle) as libelle,
        trim(categorie) as categorie,
        trim(sous_categorie) as sous_categorie,
        trim(marque) as marque,
        trim(fournisseur) as code_fournisseur,
        replace(trim(prix_catalogue), ',', '.')::numeric(10, 2) as prix_catalogue_dh,
        trim(valide_depuis)::date as date_debut
    from {{ source('raw', 'ref_produits') }}
),
scd as (
    select
        *,
        (lead(date_debut) over (partition by sku order by date_debut) - interval '1 day')::date as date_fin,
        (lead(date_debut) over (partition by sku order by date_debut) is null) as est_courant
    from bruts
)
select * from scd
