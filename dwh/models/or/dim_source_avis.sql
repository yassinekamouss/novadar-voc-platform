{{ config(post_hook="{{ cle_primaire('id_source_avis') }}") }}

select -1 as id_source_avis, 'inconnu'::text as source_avis, 5 as echelle_native
union all
select 1, 'site', 5
union all
select 2, 'EchoAvis', 10
