-- Vérifie que la couche sémantique publiée restitue exactement tous les repères du sujet (2024 et 2025).
with vr as (
    select
        annee,
        sum(unites_vendues) as unites,
        count(distinct id_commande) as cmd,
        round(sum(unites_retournees) * 100.0 / sum(unites_vendues), 1) as taux_retour,
        round(
            sum(unites_retournees) filter (where categorie = 'Petit électroménager') * 100.0
            / sum(unites_vendues) filter (where categorie = 'Petit électroménager'),
            1
        ) as taux_pem
    from {{ ref('v_ventes_retours') }}
    where annee in (2024, 2025)
    group by annee
),
nps as (
    select
        annee,
        round((sum(est_promoteur) - sum(est_detracteur)) * 100.0 / sum(nb_reponses), 1) as val_nps
    from {{ ref('v_nps') }}
    where annee in (2024, 2025)
    group by annee
),
avis as (
    select
        annee,
        round(sum(note_sur_5) / sum(nb_avis), 2) as note_moy
    from {{ ref('v_avis') }}
    where annee in (2024, 2025)
    group by annee
),
otd_sud as (
    select
        annee,
        round(sum(colis_a_temps) * 100.0 / sum(colis_livres), 1) as otd
    from {{ ref('v_livraisons') }}
    where annee in (2024, 2025) and semestre = 'S2' and region = 'Sud'
    group by annee
),
sav as (
    select
        annee,
        round(sum(nb_tickets) * 100.0 / sum(nb_commandes), 1) as tk100
    from {{ ref('v_pression_sav') }}
    where annee in (2024, 2025)
    group by annee
)
select 'vr_2024' as echec from vr where annee = 2024 and (unites <> 92166 or cmd <> 59835 or taux_retour <> 5.2 or taux_pem <> 4.6)
union all
select 'vr_2025' from vr where annee = 2025 and (unites <> 102195 or cmd <> 66140 or taux_retour <> 6.8 or taux_pem <> 8.6)
union all
select 'nps_2024' from nps where annee = 2024 and val_nps <> 39.9
union all
select 'nps_2025' from nps where annee = 2025 and val_nps <> 36.6
union all
select 'avis_2024' from avis where annee = 2024 and note_moy <> 3.78
union all
select 'avis_2025' from avis where annee = 2025 and note_moy <> 3.67
union all
select 'otd_sud_2024' from otd_sud where annee = 2024 and otd <> 91.1
union all
select 'otd_sud_2025' from otd_sud where annee = 2025 and otd <> 70.9
union all
select 'sav_2024' from sav where annee = 2024 and tk100 <> 8.4
union all
select 'sav_2025' from sav where annee = 2025 and tk100 <> 9.4
