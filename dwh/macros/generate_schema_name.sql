{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- set suffixe = env_var('VOC_SUFFIXE_SCHEMA', '') -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}{{ suffixe }}
    {%- else -%}
        {{ custom_schema_name | trim }}{{ suffixe }}
    {%- endif -%}
{%- endmacro %}
