select
    date_nuit,
    flux,
    fichier,
    segment,
    lignes_lues,
    lignes_chargees,
    statut,
    message,
    debut
from audit.etl_journal
where statut in ('bloque', 'ignore')
   or message like '%Data Steward%'
   or message like '%notes sur 10%'
order by coalesce(date_nuit, debut::date), debut
