-- Vérifie l'intégrité SCD Type 2 sur dim_produit et dim_client :
-- 1) exactement une seule version courante par clé métier ;
-- 2) aucun chevauchement d'intervalles [date_debut, date_fin].
with erreurs_produit as (
    select sku as cle, 'plusieurs_ou_zero_courant_produit' as erreur
    from {{ ref('dim_produit') }}
    where id_produit > 0
    group by sku
    having count(*) filter (where est_courant) <> 1
),
chevauchement_produit as (
    select a.sku as cle, 'chevauchement_produit' as erreur
    from {{ ref('dim_produit') }} a
    inner join {{ ref('dim_produit') }} b
        on a.sku = b.sku
       and a.id_produit <> b.id_produit
       and a.date_debut <= coalesce(b.date_fin, date '9999-12-31')
       and coalesce(a.date_fin, date '9999-12-31') >= b.date_debut
    where a.id_produit > 0 and b.id_produit > 0
),
erreurs_client as (
    select id_client as cle, 'plusieurs_ou_zero_courant_client' as erreur
    from {{ ref('dim_client') }}
    where id_client_sk > 0
    group by id_client
    having count(*) filter (where est_courant) <> 1
)
select * from erreurs_produit
union all
select * from chevauchement_produit
union all
select * from erreurs_client
