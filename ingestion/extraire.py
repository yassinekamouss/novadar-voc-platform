"""Lot 3 — Extraction contrôlée des sources vers la zone Bronze (Parquet daté) et le schéma PostgreSQL `raw`.

Fonctionnalités :
  - Détection automatique des formats CSV français (`;` + virgule décimale) vs ISO (`,`) et JSON Lines.
  - Empreinte SHA-256 anti-rejeu (ignore automatiquement un fichier livré deux fois, ex. `ventes_20260115 (1).csv`).
  - Blocage automatique des fichiers vides (`tickets_20260114.csv`) avec alerte critique.
  - Contrôle de volume glissant sur 30 chargements (< 50 % de la moyenne -> blocage, ex. `tickets_20260202.csv`).
  - Adaptation tracée du contrat de schéma Helpdesk v2 (`ticket_id`, `code_motif`, `csat`) et détection des notes `/10` EchoAvis.
  - Commande de déblocage humain supervisé (`forcer`) exigeant un motif métier écrit par le Data Steward.
  - Avancement transactionnel du repère (`audit.etl_controle`) uniquement après succès complet.

Usage :
    python -m ingestion.extraire historique
    python -m ingestion.extraire nuits 2026-01-01 2026-02-28
    python -m ingestion.extraire forcer tickets "nouvel outil de support, compte rendu du 21/01/2026"
"""
import datetime as dt
import glob
import hashlib
import io
import json
import os
import subprocess
import sys
import uuid

import pandas as pd
import psycopg2
from dotenv import load_dotenv

from ingestion.contrats import (
    COLONNES_OPTIONNELLES,
    COLONNES_REPERE,
    FLUX_CONTROLE_VOLUME,
    RENOMMAGE_TICKETS_V2,
    SCHEMAS,
)

load_dotenv()

SRC = os.environ.get('VOC_SOURCES', 'data/sources')
BRONZE = os.environ.get('VOC_BRONZE', 'data/bronze')
DSN = os.environ.get('VOC_DSN', 'host=localhost port=5432 dbname=novadar user=voc_admin password=voc_pipeline_dev')
try:
    VERSION = subprocess.run(
        ['git', 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True
    ).stdout.strip() or 'dev'
except Exception:
    VERSION = os.environ.get('VOC_CODE_VERSION', 'airflow')


class ControleBloquant(Exception):
    """Exception levée lorsqu'un garde-fou de qualité bloque la publication d'un fichier."""


def cnx():
    return psycopg2.connect(DSN)


def init_raw_et_audit():
    """Garantit l'existence des tables d'audit et des tables miroirs `raw.<flux>` en texte brut."""
    with cnx() as c, c.cursor() as cur:
        cur.execute("""
        CREATE TABLE IF NOT EXISTS audit.etl_controle (
            flux TEXT PRIMARY KEY,
            dernier_repere TIMESTAMP NOT NULL,
            mis_a_jour_le TIMESTAMP NOT NULL DEFAULT now()
        );
        CREATE TABLE IF NOT EXISTS audit.etl_journal (
            id_execution UUID PRIMARY KEY,
            flux TEXT NOT NULL,
            fichier TEXT NOT NULL,
            segment TEXT NOT NULL DEFAULT 'tous',
            date_nuit DATE,
            debut TIMESTAMP NOT NULL,
            fin TIMESTAMP NOT NULL DEFAULT now(),
            lignes_lues INT NOT NULL DEFAULT 0,
            lignes_chargees INT NOT NULL DEFAULT 0,
            lignes_rejetees INT NOT NULL DEFAULT 0,
            statut TEXT NOT NULL CHECK (statut IN ('succes', 'echec', 'bloque', 'ignore')),
            message TEXT,
            version_code TEXT
        );
        CREATE TABLE IF NOT EXISTS audit.fichiers_charges (
            empreinte TEXT PRIMARY KEY,
            fichier TEXT NOT NULL,
            flux TEXT NOT NULL,
            charge_le TIMESTAMP NOT NULL DEFAULT now()
        );
        CREATE TABLE IF NOT EXISTS audit.alertes (
            id SERIAL PRIMARY KEY,
            emise_le TIMESTAMP NOT NULL DEFAULT now(),
            date_evenement DATE,
            niveau TEXT NOT NULL CHECK (niveau IN ('info', 'vigilance', 'critique')),
            flux TEXT NOT NULL,
            message TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS audit.regimes_volume (
            flux TEXT PRIMARY KEY,
            date_bascule DATE NOT NULL,
            motif TEXT NOT NULL,
            valide_le TIMESTAMP NOT NULL DEFAULT now()
        );
        """)
        for flux, cols in SCHEMAS.items():
            colonnes_sql = ', '.join(f'"{col}" TEXT' for col in cols)
            cur.execute(
                f'CREATE TABLE IF NOT EXISTS raw.{flux} '
                f'({colonnes_sql}, _fichier TEXT, _id_execution UUID, _charge_le TIMESTAMP)'
            )


def empreinte_sha256(chemin: str) -> str:
    h = hashlib.sha256()
    with open(chemin, 'rb') as f:
        for bloc in iter(lambda: f.read(65536), b''):
            h.update(bloc)
    return h.hexdigest()


def parser_dates_mixtes(serie: pd.Series) -> pd.Series:
    """Parse de façon robuste les dates ISO (avec ou sans fuseau) et les dates françaises JJ/MM/AAAA HH:MM."""
    s = serie.astype(str).str.strip()
    # Troncature sécurisée du suffixe de fuseau (+01:00) pour comparaison homogène de repères locaux
    s_clean = s.str.replace(r'([+-]\d{2}:\d{2}|Z)$', '', regex=True)
    iso_mask = s_clean.str.match(r'^\d{4}-\d{2}-\d{2}')
    out = pd.to_datetime(s_clean.where(iso_mask), errors='coerce')
    fr_parsed = pd.to_datetime(s_clean.where(~iso_mask), format='%d/%m/%Y %H:%M', errors='coerce')
    return out.fillna(fr_parsed)


def lire_fichier(chemin: str, flux: str) -> tuple[pd.DataFrame, list[str]]:
    """Lit un fichier CSV (auto-détection `;` vs `,`) ou JSONL en conservant toutes les valeurs sous forme de chaînes."""
    notes_controle = []
    if os.path.getsize(chemin) == 0:
        return pd.DataFrame(), notes_controle

    if chemin.endswith('.jsonl'):
        enregistrements = []
        with open(chemin, encoding='utf-8') as f:
            for ligne in f:
                ligne = ligne.strip()
                if ligne:
                    enregistrements.append(json.loads(ligne))
        if not enregistrements:
            return pd.DataFrame(), notes_controle
        df = pd.DataFrame(enregistrements)
        df = df.where(df.notna(), '').astype(str)
    else:
        with open(chemin, encoding='utf-8') as f:
            premiere_ligne = f.readline()
        sep = ';' if ';' in premiere_ligne else ','
        if sep == ';':
            notes_controle.append('format CSV français (;) détecté')
        df = pd.read_csv(chemin, sep=sep, dtype=str, keep_default_na=False)

    # Gestion explicite du changement d'outil Helpdesk du 02/02/2026
    if flux == 'tickets':
        if set(RENOMMAGE_TICKETS_V2.keys()).issubset(df.columns):
            df = df.rename(columns=RENOMMAGE_TICKETS_V2)
            df['outil_source'] = 'helpdesk_v2'
            notes_controle.append('schéma nouvel outil Helpdesk v2 adapté')
        else:
            df['outil_source'] = 'helpdesk_v1'

    # Contrôle des notes hors [1..5] sur les avis (plateforme EchoAvis sur 10)
    if flux == 'avis' and 'note' in df.columns and len(df) > 0:
        notes_num = pd.to_numeric(df['note'].str.replace(',', '.'), errors='coerce')
        nb_sur_10 = int((notes_num > 5).sum())
        if nb_sur_10 > 0:
            notes_controle.append(f'{nb_sur_10} notes sur 10 détectées (EchoAvis -> conversion /5 en couche argent)')

    return df, notes_controle


def journaliser(cur, entree: dict):
    cur.execute(
        """
        INSERT INTO audit.etl_journal (
            id_execution, flux, fichier, segment, date_nuit, debut, fin,
            lignes_lues, lignes_chargees, lignes_rejetees, statut, message, version_code
        ) VALUES (
            %(id)s, %(flux)s, %(fichier)s, %(segment)s, %(jour)s, %(debut)s, now(),
            %(lues)s, %(chargees)s, %(rejetees)s, %(statut)s, %(message)s, %(version)s
        )
        """,
        entree,
    )


def moyenne_glissante_30(cur, flux: str, segment: str) -> float | None:
    """Calcule la moyenne des 30 derniers chargements réussis pour ce flux et ce segment de régime."""
    cur.execute(
        """
        SELECT avg(lignes_chargees), count(*)
        FROM (
            SELECT lignes_chargees
            FROM audit.etl_journal
            WHERE flux = %s AND segment = %s AND statut = 'succes'
            ORDER BY date_nuit DESC NULLS LAST, debut DESC
            LIMIT 30
        ) t
        """,
        (flux, segment),
    )
    moy, nb = cur.fetchone()
    if moy is not None and nb >= 10:
        return float(moy)
    return None


def segment_effectif(cur, flux: str, segment_base: str, jour: dt.date | None) -> str:
    """Bascule sur le segment post-migration si le Data Steward a officiellement validé un nouveau régime de volume."""
    if segment_base != 'quotidien' or jour is None:
        return segment_base
    cur.execute('SELECT date_bascule FROM audit.regimes_volume WHERE flux = %s', (flux,))
    row = cur.fetchone()
    if row and jour >= row[0]:
        return 'quotidien_v2'
    return segment_base


def charger_fichier(
    chemin: str,
    flux: str,
    segment: str = 'tous',
    jour: dt.date | None = None,
    controle_volume: bool = True,
    motif_validation: str | None = None,
) -> dict:
    """Exécute la chaîne complète : contrôles -> Parquet Bronze -> COPY raw -> repère -> journal d'audit."""
    idx = str(uuid.uuid4())
    debut = dt.datetime.now()
    nom = os.path.basename(chemin)
    repere_col = COLONNES_REPERE.get(flux)

    with cnx() as c, c.cursor() as cur:
        seg = segment_effectif(cur, flux, segment, jour)
        j = dict(
            id=idx, flux=flux, fichier=nom, segment=seg, jour=jour, debut=debut,
            lues=0, chargees=0, rejetees=0, statut='succes', message='', version=VERSION,
        )
        try:
            # 1. Garde-fou fichier vide (avant même l'empreinte, pour qu'un fichier vide re-livré soit toujours bloqué)
            if os.path.getsize(chemin) == 0:
                raise ControleBloquant('fichier vide (0 octet)')

            # 2. Garde-fou anti-doublon par empreinte cryptographique SHA-256
            h = empreinte_sha256(chemin)
            cur.execute('SELECT fichier FROM audit.fichiers_charges WHERE empreinte = %s', (h,))
            deja = cur.fetchone()
            if deja:
                j.update(statut='ignore', message=f'empreinte SHA-256 déjà connue (identique à {deja[0]})')
                journaliser(cur, j)
                return j

            # 3. Lecture et contrôle du contrat de schéma
            df, notes_controle = lire_fichier(chemin, flux)
            j['lues'] = len(df)
            if len(df) == 0:
                raise ControleBloquant('fichier vide (aucun enregistrement)')

            attendues = SCHEMAS[flux]
            optionnelles = COLONNES_OPTIONNELLES.get(flux, set())
            manquantes = [col for col in attendues if col not in df.columns and col not in optionnelles]
            if manquantes:
                raise ControleBloquant(f'contrat de schéma rompu — colonnes manquantes : {manquantes}')
            for col in attendues:
                if col not in df.columns:
                    df[col] = ''
            df = df[attendues].fillna('')

            # 4. Garde-fou de volume sur les chargements quotidiens (< 50 % de la moyenne des 30 derniers chargements,
            #    applicable dès que le régime nominal dépasse 15 lignes/jour afin d'éviter le bruit de Poisson à faible effectif)
            if flux in FLUX_CONTROLE_VOLUME and seg.startswith('quotidien') and controle_volume:
                moy30 = moyenne_glissante_30(cur, flux, seg)
                if moy30 is not None and moy30 >= 15.0 and len(df) < 0.5 * moy30:
                    raise ControleBloquant(
                        f'volume anormal : {len(df)} lignes pour une moyenne de {moy30:.1f} sur les 30 derniers chargements'
                    )

            # 5. Archive immuable en zone de transit Bronze (Parquet partitionné par date)
            d_part = jour or debut.date()
            rep_bronze = os.path.join(BRONZE, flux, f'date={d_part:%Y-%m-%d}')
            os.makedirs(rep_bronze, exist_ok=True)
            df_meta = df.assign(_fichier=nom, _id_execution=idx, _charge_le=debut.isoformat())
            df_meta.to_parquet(os.path.join(rep_bronze, f'part-{idx[:8]}.parquet'), index=False)

            # 6. Chargement atomique haute performance dans PostgreSQL `raw.<flux>` via COPY
            buf = io.StringIO()
            df_meta.to_csv(buf, index=False, header=False)
            buf.seek(0)
            cols_sql = ', '.join(f'"{col}"' for col in attendues) + ', _fichier, _id_execution, _charge_le'
            cur.copy_expert(f"COPY raw.{flux} ({cols_sql}) FROM STDIN WITH (FORMAT csv, NULL '')", buf)

            # 7. Enregistrement de l'empreinte et avancement du repère temporel
            cur.execute(
                'INSERT INTO audit.fichiers_charges (empreinte, fichier, flux) VALUES (%s, %s, %s)',
                (h, nom, flux),
            )
            j['chargees'] = len(df)

            if repere_col and len(df) > 0:
                ts_max = parser_dates_mixtes(df[repere_col]).max()
                if pd.notna(ts_max):
                    cur.execute(
                        """
                        INSERT INTO audit.etl_controle (flux, dernier_repere, mis_a_jour_le)
                        VALUES (%s, %s, now())
                        ON CONFLICT (flux) DO UPDATE
                        SET dernier_repere = GREATEST(audit.etl_controle.dernier_repere, EXCLUDED.dernier_repere),
                            mis_a_jour_le = now()
                        """,
                        (flux, ts_max.to_pydatetime()),
                    )

            messages = []
            if motif_validation:
                messages.append(f'chargé après validation du Data Steward : {motif_validation}')
            messages.extend(notes_controle)
            j['message'] = ' ; '.join(messages)

            if any('notes sur 10' in m for m in notes_controle):
                cur.execute(
                    "INSERT INTO audit.alertes (date_evenement, niveau, flux, message) VALUES (%s, 'vigilance', %s, %s)",
                    (jour, flux, f"{nom} : {j['message']}"),
                )

            journaliser(cur, j)

        except ControleBloquant as err:
            c.rollback()
            j.update(statut='bloque', message=str(err))
            with cnx() as c2, c2.cursor() as cur2:
                journaliser(cur2, j)
                cur2.execute(
                    "INSERT INTO audit.alertes (date_evenement, niveau, flux, message) VALUES (%s, 'critique', %s, %s)",
                    (jour, flux, f'{nom} : {err}'),
                )

    return j


def afficher(j: dict):
    etiquette = {'succes': 'OK     ', 'bloque': 'BLOQUÉ ', 'ignore': 'IGNORÉ ', 'echec': 'ÉCHEC  '}[j['statut']]
    print(
        f"{etiquette} {j['flux']:<26} {j['fichier']:<34} "
        f"lues={j['lues']:>7}  chargées={j['chargees']:>7}  {j['message']}"
    )


def charger_historique(verbeux: bool = True) -> list[dict]:
    """Charge l'intégralité des référentiels, le CRM, les avis annotés et l'historique 2022–2025."""
    init_raw_et_audit()
    journaux = []

    referentiels = [
        ('referentiels/produits.csv', 'ref_produits'),
        ('referentiels/fournisseurs.csv', 'ref_fournisseurs'),
        ('referentiels/transporteurs.csv', 'ref_transporteurs'),
        ('referentiels/villes.csv', 'ref_villes'),
        ('referentiels/motifs_retour.csv', 'ref_motifs_retour'),
        ('referentiels/themes.csv', 'ref_themes'),
        ('referentiels/catalogue_actions.csv', 'ref_catalogue_actions'),
        ('referentiels/correspondance_codes_articles.csv', 'ref_correspondance_articles'),
        ('crm/clients.csv', 'crm_clients'),
        ('crm/segments_fidelite.csv', 'crm_segments_fidelite'),
        ('avis/avis_annotes_qualite.csv', 'avis_annotes'),
    ]
    for rel, flux in referentiels:
        j = charger_fichier(os.path.join(SRC, rel), flux, segment='referentiel', controle_volume=False)
        journaux.append(j)
        if verbeux:
            afficher(j)

    flux_periodiques = [
        ('ventes', 'csv'),
        ('retours', 'csv'),
        ('livraisons', 'jsonl'),
        ('avis', 'jsonl'),
        ('nps', 'csv'),
        ('tickets', 'csv'),
    ]
    # Années 2022 à 2024 (fichiers annuels)
    for an in (2022, 2023, 2024):
        for flux, ext in flux_periodiques:
            chemin = os.path.join(SRC, flux, f'{flux}_{an}.{ext}')
            if os.path.exists(chemin):
                j = charger_fichier(chemin, flux, segment='annuel', jour=dt.date(an, 12, 31), controle_volume=False)
                journaux.append(j)
                if verbeux:
                    afficher(j)

    # Année 2025 (fichiers mensuels)
    for m in range(1, 13):
        for flux, ext in flux_periodiques:
            chemin = os.path.join(SRC, flux, f'{flux}_2025-{m:02d}.{ext}')
            if os.path.exists(chemin):
                j = charger_fichier(chemin, flux, segment='mensuel', jour=dt.date(2025, m, 28), controle_volume=False)
                journaux.append(j)
                if verbeux:
                    afficher(j)

    return journaux


def charger_nuit(jour: dt.date, verbeux: bool = True) -> list[dict]:
    """Exécute l'extraction nocturne d'une date quotidienne (ex. 2026-01-01 à 2026-02-28)."""
    init_raw_et_audit()
    journaux = []
    flux_quotidiens = [
        ('ventes', 'csv'),
        ('retours', 'csv'),
        ('livraisons', 'jsonl'),
        ('avis', 'jsonl'),
        ('nps', 'csv'),
        ('tickets', 'csv'),
    ]
    ymd = f'{jour:%Y%m%d}'
    for flux, ext in flux_quotidiens:
        motif_glob = os.path.join(SRC, flux, f'{flux}_{ymd}*.{ext}')
        # Tri déterministe (longueur puis ordre lexicographique) : le fichier original passe avant une copie "(1)"
        fichiers = sorted(glob.glob(motif_glob), key=lambda p: (len(os.path.basename(p)), os.path.basename(p)))
        for f in fichiers:
            j = charger_fichier(f, flux, segment='quotidien', jour=jour, controle_volume=True)
            journaux.append(j)
            if verbeux:
                afficher(j)
    return journaux


def forcer_flux(flux: str, motif: str, date_cible: dt.date | None = None) -> list[dict]:
    """Débloque un flux mis en quarantaine pour anomalie de volume après validation écrite du Data Steward."""
    if not motif or len(motif.strip()) < 10:
        raise ValueError("Un motif explicite du Data Steward (au moins 10 caractères) est exigé pour forcer un chargement.")

    with cnx() as c, c.cursor() as cur:
        params = [flux]
        filtre_date = ''
        if date_cible:
            filtre_date = ' AND date_nuit = %s'
            params.append(date_cible)
        cur.execute(
            f"""
            SELECT DISTINCT fichier, date_nuit
            FROM audit.etl_journal
            WHERE flux = %s AND statut = 'bloque' AND message LIKE 'volume anormal%%' {filtre_date}
            ORDER BY date_nuit
            """,
            params,
        )
        bloques = cur.fetchall()

    if not bloques:
        print(f"Aucun fichier bloqué pour anomalie de volume trouvé sur le flux '{flux}'.")
        return []

    premiere_date = bloques[0][1]
    with cnx() as c, c.cursor() as cur:
        if premiere_date:
            cur.execute(
                """
                INSERT INTO audit.regimes_volume (flux, date_bascule, motif, valide_le)
                VALUES (%s, %s, %s, now())
                ON CONFLICT (flux) DO UPDATE
                SET date_bascule = EXCLUDED.date_bascule, motif = EXCLUDED.motif, valide_le = now()
                """,
                (flux, premiere_date, motif.strip()),
            )

    resultats = []
    for nom_fichier, d_nuit in bloques:
        chemin = os.path.join(SRC, flux, nom_fichier)
        if os.path.exists(chemin):
            j = charger_fichier(
                chemin, flux, segment='quotidien_v2', jour=d_nuit,
                controle_volume=False, motif_validation=motif.strip(),
            )
            afficher(j)
            resultats.append(j)
    return resultats


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python -m ingestion.extraire [historique | nuit YYYY-MM-DD | nuits D1 D2 | forcer <flux> <motif>]")
        sys.exit(1)

    cmd = sys.argv[1]
    if cmd == 'historique':
        charger_historique(verbeux=True)
    elif cmd == 'nuit':
        charger_nuit(dt.date.fromisoformat(sys.argv[2]), verbeux=True)
    elif cmd == 'nuits':
        d1, d2 = dt.date.fromisoformat(sys.argv[2]), dt.date.fromisoformat(sys.argv[3])
        courant = d1
        while courant <= d2:
            res = charger_nuit(courant, verbeux=False)
            incidents = [x for x in res if x['statut'] != 'succes' or x['message']]
            resume = f"Nuit du {courant:%d/%m/%Y} : {len(res)} fichier(s), {sum(x['chargees'] for x in res):>4} lignes"
            if incidents:
                details = ' | '.join(
                    f"{x['statut'].upper()} {x['fichier']} ({x['message']})"
                    for x in incidents if x['statut'] != 'succes' or 'notes sur 10' in x['message']
                )
                if details:
                    resume += f" — {details}"
            print(resume)
            courant += dt.timedelta(days=1)
    elif cmd == 'forcer':
        flux_arg = sys.argv[2]
        motif_arg = sys.argv[3]
        date_opt = dt.date.fromisoformat(sys.argv[4]) if len(sys.argv) > 4 else None
        forcer_flux(flux_arg, motif_arg, date_opt)
    else:
        print(f"Commande inconnue : {cmd}")
        sys.exit(1)
