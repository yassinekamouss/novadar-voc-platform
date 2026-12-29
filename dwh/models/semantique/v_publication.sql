select
    coalesce(max(publie_le), now()) as derniere_publication,
    max(date_donnees) as derniere_date_donnees,
    count(*) filter (where statut = 'publiee')::int as nb_publications_validees
from audit.publication
where statut = 'publiee'
