"""Orchestrateur local du pipeline décisionnel NovaDar avec Publication Atomique « Bleu / Vert ».

Chaîne exécutée (strictement identique au DAG Airflow nocturne) :
  1. extraire_controler_charger : ingestion incrémentale vers Bronze Parquet & raw.* (arrêt si incident bloquant) ;
  2. preparer_construction      : création des schémas isolés argent_build, or_build, semantique_build et report
                                  des tables persistantes (fait_vente incrémentale, fait_theme_verbatim MLOps) ;
  3. dbt seed + dbt run         : transformations Silver -> Gold -> Semantic dans *_build (aucun impact sur la prod) ;
  4. classer_verbatims          : scoring NLP incrémental des nouveaux textes et rafraîchissement de pont_verbatim_theme ;
  5. dbt test                   : exécution des tests génériques et singuliers métier sur *_build ;
  6. publier (bascule atomique) : en UNE SEULE transaction SQL, renomme les schémas *_build en production,
                                  rétablit les droits RBAC et journalise dans audit.publication.

Usage :
    python orchestrer.py --reconstruction-complete
    python orchestrer.py --sans-ingestion
    python orchestrer.py 2026-02-15
"""
import datetime as dt
import os
import subprocess
import sys
import uuid

import psycopg2
from dotenv import load_dotenv

from ingestion.extraire import DSN, charger_nuit

load_dotenv()

COUCHES = ['argent', 'or', 'semantique']
TABLES_REPORTEES = {
    'or': ['fait_vente', 'fait_theme_verbatim'],
}
ROLES_LECTEURS = (
    'bi_lecteur, assistant_lecteur, '
    'resp_nord, resp_centre, resp_fes_meknes, resp_oriental, resp_sud'
)


def etape(nom: str, fn) -> bool:
    t0 = dt.datetime.now()
    print(f"[{t0:%H:%M:%S}] ▶ {nom}", flush=True)
    ok = fn()
    statut = '✔' if ok else '✖'
    print(f"[{dt.datetime.now():%H:%M:%S}] {statut} {nom}", flush=True)
    return ok


def executer_dbt(commande: str, suffixe: str = '_build') -> bool:
    env = dict(
        os.environ,
        VOC_SUFFIXE_SCHEMA=suffixe,
        DBT_PROFILES_DIR='.',
        DO_NOT_TRACK='1',
    )
    dwh_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'dwh')
    res = subprocess.run(
        f"dbt {commande}",
        cwd=dwh_dir,
        shell=True,
        capture_output=True,
        text=True,
        env=env,
    )
    sortie = (res.stdout + '\n' + res.stderr).strip()
    if sortie:
        lignes = sortie.splitlines()
        extrait = '\n'.join(lignes[-25:])
        print(extrait)
    return res.returncode == 0


def preparer_construction(complete: bool = False) -> bool:
    with psycopg2.connect(DSN) as c, c.cursor() as cur:
        for schema in COUCHES:
            cur.execute(f'DROP SCHEMA IF EXISTS "{schema}_build" CASCADE; CREATE SCHEMA "{schema}_build"')
        for schema, tables in TABLES_REPORTEES.items():
            for table in tables:
                if complete and table == 'fait_vente':
                    continue
                cur.execute('SELECT to_regclass(%s)', (f'"{schema}".{table}',))
                if cur.fetchone()[0]:
                    cur.execute(f'CREATE TABLE "{schema}_build".{table} (LIKE "{schema}".{table} INCLUDING ALL)')
                    cur.execute(f'INSERT INTO "{schema}_build".{table} SELECT * FROM "{schema}".{table}')
                elif table == 'fait_theme_verbatim':
                    cur.execute("""
                        CREATE TABLE "or_build".fait_theme_verbatim (
                            id_verbatim TEXT NOT NULL,
                            type_source TEXT NOT NULL CHECK (type_source IN ('avis', 'ticket', 'nps')),
                            code_theme TEXT NOT NULL,
                            probabilite REAL NOT NULL,
                            poids NUMERIC(6, 4) NOT NULL,
                            polarite_predite TEXT NOT NULL CHECK (polarite_predite IN ('negatif', 'neutre', 'positif')),
                            termes_contributifs TEXT,
                            version_modele TEXT NOT NULL,
                            classe_le TIMESTAMP NOT NULL DEFAULT now(),
                            PRIMARY KEY (id_verbatim, type_source, code_theme, version_modele)
                        )
                    """)
    return True


def scorer_verbatims_si_disponible() -> bool:
    scorer_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ml', 'scorer.py')
    modele_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ml', 'artifacts', 'classifieur_themes.joblib')
    if not (os.path.exists(scorer_path) and os.path.exists(modele_path)):
        return True
    env = dict(os.environ, VOC_SCHEMA_OR='or_build')
    res = subprocess.run([sys.executable, '-m', 'ml.scorer'], capture_output=True, text=True, env=env)
    if res.stdout.strip():
        print(res.stdout.strip())
    if res.returncode != 0:
        print(res.stderr)
        return False
    return executer_dbt('run --select pont_verbatim_theme+', suffixe='_build')


def publier(id_execution: str, date_donnees: dt.date | None = None) -> bool:
    """Bascule atomique Bleu/Vert dans une transaction unique."""
    with psycopg2.connect(DSN) as c, c.cursor() as cur:
        cur.execute("SET lock_timeout = '30s'")
        for schema in COUCHES:
            cur.execute(f'DROP SCHEMA IF EXISTS "{schema}_old" CASCADE')
            cur.execute('SELECT 1 FROM pg_namespace WHERE nspname = %s', (schema,))
            if cur.fetchone():
                cur.execute(f'ALTER SCHEMA "{schema}" RENAME TO "{schema}_old"')
            cur.execute(f'ALTER SCHEMA "{schema}_build" RENAME TO "{schema}"')
        cur.execute(f'GRANT USAGE ON SCHEMA semantique TO {ROLES_LECTEURS}')
        cur.execute(
            """
            INSERT INTO audit.publication (date_donnees, id_execution, statut, message)
            VALUES (%s, %s, 'publiee', %s)
            """,
            (date_donnees, id_execution, 'bascule atomique réussie des schémas argent, or et semantique'),
        )
    with psycopg2.connect(DSN) as c, c.cursor() as cur:
        for schema in COUCHES:
            cur.execute(f'DROP SCHEMA IF EXISTS "{schema}_old" CASCADE')
    return True


def refuser(id_execution: str, motif: str, date_donnees: dt.date | None = None):
    with psycopg2.connect(DSN) as c, c.cursor() as cur:
        cur.execute(
            "INSERT INTO audit.publication (date_donnees, id_execution, statut, message) VALUES (%s, %s, 'refusee', %s)",
            (date_donnees, id_execution, motif),
        )
        cur.execute(
            "INSERT INTO audit.alertes (date_evenement, niveau, flux, message) VALUES (%s, 'critique', 'publication', %s)",
            (date_donnees, motif),
        )
    print(f"Publication refusée ({motif}) : la version publiée précédente reste intacte.")


def executer_pipeline(jour: dt.date | None = None, complete: bool = False, select_test: str = '') -> bool:
    id_exec = str(uuid.uuid4())
    if jour:
        def _ing():
            journaux = charger_nuit(jour)
            return not any(j['statut'] == 'bloque' for j in journaux)
        if not etape(f'extraire_controler_charger ({jour})', _ing):
            refuser(id_exec, f"contrôle bloquant à l'ingestion de la nuit du {jour:%d/%m/%Y}", jour)
            return False

    if not etape('preparer_construction', lambda: preparer_construction(complete)):
        return False
    if not etape('dbt_seed', lambda: executer_dbt('seed')):
        refuser(id_exec, 'échec de dbt seed', jour)
        return False
    cmd_run = 'run' + (' --full-refresh' if complete else '')
    if not etape('dbt_run', lambda: executer_dbt(cmd_run)):
        refuser(id_exec, 'échec de dbt run', jour)
        return False
    if not etape('scorer_verbatims_nlp', scorer_verbatims_si_disponible):
        refuser(id_exec, 'échec du scoring NLP des verbatims', jour)
        return False
    cmd_test = 'test' + (f' --select {select_test}' if select_test else '')
    if not etape('dbt_test', lambda: executer_dbt(cmd_test)):
        refuser(id_exec, 'échec des tests de qualité dbt', jour)
        return False
    return etape('publier (bascule atomique Bleu/Vert)', lambda: publier(id_exec, jour))


if __name__ == '__main__':
    args = sys.argv[1:] or ['--sans-ingestion']
    complete_flag = '--reconstruction-complete' in args
    dates = [a for a in args if not a.startswith('--')]
    jour_cible = dt.date.fromisoformat(dates[0]) if dates else None
    succes = executer_pipeline(jour=jour_cible, complete=complete_flag)
    sys.exit(0 if succes else 1)
