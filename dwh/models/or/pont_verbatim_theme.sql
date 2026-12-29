{{ config(post_hook="{{ cle_primaire('id_verbatim, type_source, id_theme') }}") }}

with version_active as (
    select max(version_modele) as version_courante
    from "{{ this.schema }}".fait_theme_verbatim
),
themes_courants as (
    select
        ftv.id_verbatim,
        ftv.type_source,
        ftv.code_theme,
        ftv.probabilite,
        ftv.polarite_predite,
        ftv.termes_contributifs,
        ftv.version_modele,
        count(*) over (partition by ftv.id_verbatim, ftv.type_source)::int as nb_themes_verbatim
    from "{{ this.schema }}".fait_theme_verbatim ftv
    inner join version_active va
        on ftv.version_modele = va.version_courante
)
select
    tc.id_verbatim,
    tc.type_source,
    coalesce(dt.id_theme, -1) as id_theme,
    tc.code_theme,
    tc.probabilite,
    tc.nb_themes_verbatim,
    round((1.0 / tc.nb_themes_verbatim)::numeric, 6) as poids,
    tc.polarite_predite,
    tc.termes_contributifs,
    tc.version_modele
from themes_courants tc
left join {{ ref('dim_theme') }} dt
    on dt.code_theme = tc.code_theme
