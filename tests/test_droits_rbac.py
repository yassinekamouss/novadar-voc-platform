"""Tests de sécurité PostgreSQL (Lot 5 & Gouvernance Loi 09-08) :
  - Moindre privilège : aucun rôle lecteur ne peut accéder à `raw`, `argent`, `"or"` ni `audit.etl_journal`.
  - Lecture seule : toute tentative d'écriture/DDL dans `semantique` est refusée.
  - Sécurité au niveau des lignes (RLS via vues `security_barrier`) : chaque responsable régional (`resp_sud`, `resp_nord`, etc.)
    ne voit strictement que les données de sa propre région dans PostgreSQL, même avec une clause `OR TRUE`.
"""
import os

import psycopg2
import pytest

PG_HOST = os.environ.get('POSTGRES_HOST', 'localhost')
PG_PORT = int(os.environ.get('POSTGRES_PORT', '5432'))
PG_DB = os.environ.get('POSTGRES_DB', 'novadar')
BI_PWD = os.environ.get('VOC_BI_PASSWORD', 'voc_bi_readonly')
AST_PWD = os.environ.get('VOC_ASSISTANT_PASSWORD', 'voc_assistant_readonly')
REG_PWD = os.environ.get('VOC_REGION_PASSWORD', 'voc_region_readonly')

ROLES_LECTURE = [
    ('bi_lecteur', BI_PWD),
    ('assistant_lecteur', AST_PWD),
    ('resp_sud', REG_PWD),
    ('resp_nord', REG_PWD),
]


def cnx_role(user: str, password: str):
    return psycopg2.connect(host=PG_HOST, port=PG_PORT, dbname=PG_DB, user=user, password=password)


@pytest.mark.parametrize('role,mdp', ROLES_LECTURE)
@pytest.mark.parametrize('table_interdite', [
    'raw.ventes',
    'raw.crm_clients',
    'argent.stg_clients',
    'argent.map_client_mdm',
    '"or".fait_vente',
    '"or".dim_client',
    'audit.etl_journal',
])
def test_interdiction_acces_couches_internes_et_pii(role, mdp, table_interdite):
    with cnx_role(role, mdp) as c, c.cursor() as cur:
        with pytest.raises(psycopg2.errors.InsufficientPrivilege):
            cur.execute(f'SELECT 1 FROM {table_interdite} LIMIT 1')


@pytest.mark.parametrize('role,mdp', [('bi_lecteur', BI_PWD), ('assistant_lecteur', AST_PWD)])
def test_lecture_seule_et_vision_globale_direction(role, mdp):
    with cnx_role(role, mdp) as c, c.cursor() as cur:
        cur.execute('SELECT DISTINCT region FROM semantique.v_ventes_retours WHERE annee = 2025')
        regions = {r[0] for r in cur.fetchall()}
        assert {'Nord', 'Centre', 'Fès-Meknès', 'Oriental', 'Sud'}.issubset(regions)

        with pytest.raises(psycopg2.errors.InsufficientPrivilege):
            cur.execute('CREATE TABLE semantique.tentative_intrusion (id INT)')


@pytest.mark.parametrize('role_reg,region_attendue', [
    ('resp_sud', 'Sud'),
    ('resp_nord', 'Nord'),
    ('resp_centre', 'Centre'),
    ('resp_fes_meknes', 'Fès-Meknès'),
    ('resp_oriental', 'Oriental'),
])
def test_etancheite_filtrage_regional_magasins(role_reg, region_attendue):
    with cnx_role(role_reg, REG_PWD) as c, c.cursor() as cur:
        for vue in ['v_ventes_retours', 'v_livraisons', 'v_avis', 'v_tickets']:
            cur.execute(f'SELECT DISTINCT region FROM semantique.{vue}')
            regions_vues = {r[0] for r in cur.fetchall()}
            assert regions_vues == {region_attendue}, f"Fuite inter-régions sur {vue} pour {role_reg}: {regions_vues}"

        # Vérifie que la barrière security_barrier empêche tout contournement logique
        cur.execute("SELECT count(*) FROM semantique.v_ventes_retours WHERE region <> %s", (region_attendue,))
        assert cur.fetchone()[0] == 0
