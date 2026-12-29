{% macro cle_stable(expression_texte) -%}
    ((('x' || substr(md5({{ expression_texte }}), 1, 8))::bit(32)::int) & 2147483647)
{%- endmacro %}

{% macro masquer_pii(colonne_texte) -%}
    regexp_replace(
        regexp_replace(
            coalesce({{ colonne_texte }}, ''),
            '[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}',
            '[COURRIEL]',
            'g'
        ),
        '(?:(?:\+212|00212)\s*[5-7]\d{8}|\m0[5-7]\d{8}\M)',
        '[TÉLÉPHONE]',
        'g'
    )
{%- endmacro %}

{% macro cle_primaire(colonnes) -%}
    {% set nom_contrainte = ('pk_' ~ this.identifier ~ '_' ~ (modules.re.sub('[^a-z0-9]+', '_', colonnes | lower)))[:60] %}
    DO $$
    BEGIN
        IF NOT EXISTS (
            SELECT 1 FROM pg_constraint c
            WHERE c.contype = 'p'
              AND c.conrelid = '{{ this }}'::regclass
        ) THEN
            ALTER TABLE {{ this }} ADD CONSTRAINT {{ nom_contrainte }} PRIMARY KEY ({{ colonnes }});
        END IF;
    END $$;
{%- endmacro %}

{% macro filtre_region(colonne_region) -%}
    (
        not exists (
            select 1 from {{ ref('habilitations_regions') }} hr
            where hr.role_sql = current_user
        )
        or {{ colonne_region }} in (
            select hr.region from {{ ref('habilitations_regions') }} hr
            where hr.role_sql = current_user
        )
    )
{%- endmacro %}
