-- Loi 09-08 : vérifie qu'aucun numéro de téléphone marocain ni adresse courriel en clair ne subsiste
-- dans les textes libres exposés en couche Or et Sémantique, que les notes d'avis sont dans [1..5]
-- et que les 700 doublons clients ont bien été isolés par le MDM.
select 'pii_avis' as anomalie, id_avis as ref
from {{ ref('fait_avis') }}
where texte_masque ~ '[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}'
   or texte_masque ~ '(?:(?:\+212|00212)\s*[5-7]\d{8}|\m0[5-7]\d{8}\M)'

union all

select 'pii_ticket', id_ticket
from {{ ref('fait_ticket') }}
where description_masquee ~ '[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}'
   or description_masquee ~ '(?:(?:\+212|00212)\s*[5-7]\d{8}|\m0[5-7]\d{8}\M)'

union all

select 'pii_nps', id_reponse
from {{ ref('fait_reponse_nps') }}
where verbatim_masque ~ '[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}'
   or verbatim_masque ~ '(?:(?:\+212|00212)\s*[5-7]\d{8}|\m0[5-7]\d{8}\M)'

union all

select 'note_hors_bornes', id_avis
from {{ ref('fait_avis') }}
where note_sur_5 < 1.0 or note_sur_5 > 5.0

union all

select 'mdm_clients_invalide', count(*)::text
from {{ ref('anomalies_clients_doublons') }}
having count(*) <> 700
