{{ config(post_hook="{{ cle_primaire('id_produit, id_date_mois') }}") }}

with mois_calendrier as (
    select
        min(id_date) as id_date_mois,
        annee_mois,
        min(date_jour) as debut_mois,
        max(date_jour) as fin_mois
    from {{ ref('dim_date') }}
    where id_date > 0 and date_jour <= date '2026-02-28'
    group by annee_mois
),
ventes_mois as (
    select
        v.id_produit,
        to_char(v.date_commande, 'YYYY-MM') as annee_mois,
        sum(v.quantite_vendue)::int as unites_vendues,
        sum(v.montant_net_dh)::numeric(14, 2) as montant_net_dh,
        count(distinct v.id_commande)::int as nb_commandes
    from {{ ref('fait_vente') }} v
    group by v.id_produit, to_char(v.date_commande, 'YYYY-MM')
),
retours_mois as (
    select
        r.id_produit,
        to_char(r.date_vente, 'YYYY-MM') as annee_mois,
        sum(r.quantite_retournee)::int as unites_retournees,
        sum(r.quantite_retournee_defaut)::int as unites_retournees_defaut,
        sum(r.montant_rembourse_dh)::numeric(14, 2) as montant_rembourse_dh
    from {{ ref('fait_retour') }} r
    group by r.id_produit, to_char(r.date_vente, 'YYYY-MM')
),
avis_mois as (
    select
        a.id_produit,
        to_char(a.date_avis, 'YYYY-MM') as annee_mois,
        sum(a.nb_avis)::int as nb_avis,
        sum(a.note_sur_5)::numeric(12, 2) as somme_notes_sur_5,
        sum(a.est_avis_negatif)::int as nb_avis_negatifs
    from {{ ref('fait_avis') }} a
    group by a.id_produit, to_char(a.date_avis, 'YYYY-MM')
),
grille as (
    select
        dp.id_produit,
        mc.id_date_mois,
        mc.annee_mois
    from {{ ref('dim_produit') }} dp
    inner join mois_calendrier mc
        on dp.id_produit > 0
       and dp.date_debut <= mc.fin_mois
       and (dp.date_fin is null or dp.date_fin >= mc.debut_mois)
)
select
    g.id_produit,
    g.id_date_mois,
    g.annee_mois,
    coalesce(vm.nb_commandes, 0) as nb_commandes,
    coalesce(vm.unites_vendues, 0) as unites_vendues,
    coalesce(vm.montant_net_dh, 0) as montant_net_dh,
    coalesce(rm.unites_retournees, 0) as unites_retournees,
    coalesce(rm.unites_retournees_defaut, 0) as unites_retournees_defaut,
    coalesce(rm.montant_rembourse_dh, 0) as montant_rembourse_dh,
    coalesce(am.nb_avis, 0) as nb_avis,
    coalesce(am.somme_notes_sur_5, 0) as somme_notes_sur_5,
    coalesce(am.nb_avis_negatifs, 0) as nb_avis_negatifs
from grille g
left join ventes_mois vm
    on vm.id_produit = g.id_produit and vm.annee_mois = g.annee_mois
left join retours_mois rm
    on rm.id_produit = g.id_produit and rm.annee_mois = g.annee_mois
left join avis_mois am
    on am.id_produit = g.id_produit and am.annee_mois = g.annee_mois
