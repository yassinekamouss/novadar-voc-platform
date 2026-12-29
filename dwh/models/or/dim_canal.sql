{{ config(post_hook="{{ cle_primaire('id_canal') }}") }}

select -1 as id_canal, 'inconnu'::text as code_canal, 'Inconnu'::text as libelle_canal, false as est_digital
union all
select 1, 'web', 'Site Web', true
union all
select 2, 'appli', 'Application Mobile', true
union all
select 3, 'magasin', 'Magasin Physique', false
