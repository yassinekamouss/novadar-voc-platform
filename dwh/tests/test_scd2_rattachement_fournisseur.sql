-- Critère d'acceptation officiel du Lot 2 :
-- 1) Fournisseur F07 en 2025 = 20,9 % (1 670 unités retournées sur 7 993 vendues)
-- 2) Blender Vitalis 600 sous F03 = 4,7 % (311 / 6 557) vs sous F07 = 22,9 % (605 / 2 637)
with f07_2025 as (
    select
        sum(unites_vendues) as u,
        sum(unites_retournees) as r,
        round(sum(unites_retournees) * 100.0 / sum(unites_vendues), 1) as taux
    from {{ ref('v_ventes_retours') }}
    where annee = 2025 and code_fournisseur = 'F07'
),
bld_f03 as (
    select
        sum(unites_vendues) as u,
        sum(unites_retournees) as r,
        round(sum(unites_retournees) * 100.0 / sum(unites_vendues), 1) as taux
    from {{ ref('v_ventes_retours') }}
    where sku = 'PEM-BLD-600' and code_fournisseur = 'F03'
),
bld_f07 as (
    select
        sum(unites_vendues) as u,
        sum(unites_retournees) as r,
        round(sum(unites_retournees) * 100.0 / sum(unites_vendues), 1) as taux
    from {{ ref('v_ventes_retours') }}
    where sku = 'PEM-BLD-600' and code_fournisseur = 'F07'
)
select 'f07_2025' as cas, u, r, taux from f07_2025 where u <> 7993 or r <> 1670 or taux <> 20.9
union all
select 'bld_f03', u, r, taux from bld_f03 where u <> 6557 or r <> 311 or taux <> 4.7
union all
select 'bld_f07', u, r, taux from bld_f07 where u <> 2637 or r <> 605 or taux <> 22.9
