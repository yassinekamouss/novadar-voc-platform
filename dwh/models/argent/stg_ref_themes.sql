select distinct
    trim(code_theme) as code_theme,
    trim(theme) as famille_theme,
    trim(libelle) as libelle_theme
from {{ source('raw', 'ref_themes') }}
