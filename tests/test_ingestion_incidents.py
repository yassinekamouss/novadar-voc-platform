"""Tests d'intégration automatisés du Lot 3a : vérification des 4 incidents de chargement 2026 et de l'idempotence."""
import datetime as dt
import os

import psycopg2
from dotenv import load_dotenv

from ingestion.extraire import charger_nuit

load_dotenv()
DSN = os.environ.get('VOC_DSN', 'host=localhost port=5432 dbname=novadar user=voc_admin password=voc_pipeline_dev')


def q(sql, params=None):
    with psycopg2.connect(DSN) as c, c.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def test_incident_1_fichier_tickets_vide_14_janvier():
    rows = q(
        """
        SELECT statut, message
        FROM audit.etl_journal
        WHERE fichier = 'tickets_20260114.csv'
        ORDER BY debut DESC LIMIT 1
        """
    )
    assert len(rows) == 1
    assert rows[0][0] == 'bloque'
    assert 'vide' in rows[0][1].lower()

    alertes = q(
        "SELECT count(*) FROM audit.alertes WHERE flux = 'tickets' AND niveau = 'critique' AND message LIKE '%tickets_20260114.csv%'"
    )
    assert alertes[0][0] >= 1


def test_incident_2_ventes_doublon_sha256_15_janvier():
    rows = q(
        """
        SELECT statut, lignes_chargees, message
        FROM audit.etl_journal
        WHERE fichier = 'ventes_20260115 (1).csv'
        ORDER BY debut DESC LIMIT 1
        """
    )
    assert len(rows) == 1
    assert rows[0][0] == 'ignore'
    assert rows[0][1] == 0
    assert 'sha-256' in rows[0][2].lower()

    # Vérifie qu'aucune des 227 lignes du 15/01/2026 n'a été chargée deux fois
    cnt = q("SELECT count(*), count(DISTINCT (id_commande, num_ligne)) FROM raw.ventes WHERE date_commande = '2026-01-15'")
    assert cnt[0][0] == cnt[0][1] == 227


def test_incident_3_baisse_volume_tickets_02_fevrier_puis_validation_steward():
    etats = q(
        """
        SELECT statut, message
        FROM audit.etl_journal
        WHERE fichier = 'tickets_20260202.csv'
        ORDER BY debut ASC
        """
    )
    statuts = [r[0] for r in etats]
    assert 'bloque' in statuts, "La chute brutale de volume du 02/02/2026 doit d'abord être bloquée."
    assert 'succes' in statuts, "Le fichier doit ensuite être chargé après validation du Data Steward."
    msg_succes = [r[1] for r in etats if r[0] == 'succes'][-1]
    assert 'data steward' in msg_succes.lower()
    assert '21/01/2026' in msg_succes


def test_incident_4_notes_sur_10_echoavis_detectees():
    rows = q(
        """
        SELECT count(*)
        FROM audit.etl_journal
        WHERE flux = 'avis' AND statut = 'succes' AND message LIKE '%notes sur 10%'
        """
    )
    assert rows[0][0] >= 20


def test_idempotence_relance_nuit():
    avant = q("SELECT count(*) FROM raw.ventes")[0][0]
    res = charger_nuit(dt.date(2026, 2, 28), verbeux=False)
    apres = q("SELECT count(*) FROM raw.ventes")[0][0]
    assert avant == apres
    assert all(r['statut'] == 'ignore' for r in res)
