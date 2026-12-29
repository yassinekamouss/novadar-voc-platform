"""Quality Gate 0 — Vérification automatisée des repères de validation officiels sur les fichiers bruts générés.

Vérifie mathématiquement que chaque indicateur témoin exigé par le sujet (2024 vs 2025, Vitalis F03/F07,
SahelLog Sud S2, NPS, notes avis, tickets, anomalies) est exact à la décimale près.
"""
import glob
import os
import sys

import numpy as np
import pandas as pd

S = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('VOC_SOURCES', 'data/sources')


def lire_csv(f):
    if os.path.getsize(f) == 0:
        return pd.DataFrame()
    entete = open(f, encoding='utf-8').readline()
    df = pd.read_csv(f, sep=';' if ';' in entete else ',', dtype=str, keep_default_na=False)
    df['_fichier'] = os.path.basename(f)
    return df


def tous(flux, ext='csv'):
    fs = sorted(f for f in glob.glob(f'{S}/{flux}/{flux}_*.{ext}') if '(1)' not in f)
    if ext == 'csv':
        return pd.concat([lire_csv(f) for f in fs], ignore_index=True)
    return pd.concat([pd.read_json(f, lines=True, dtype=False) for f in fs if os.path.getsize(f)], ignore_index=True)


def verifier():
    num = lambda s: pd.to_numeric(s.astype(str).str.replace(',', '.'), errors='coerce')
    mp = pd.read_csv(f'{S}/referentiels/correspondance_codes_articles.csv').set_index('ancien_code').sku.to_dict()
    prod = pd.read_csv(f'{S}/referentiels/produits.csv')
    pc = prod.drop_duplicates('sku', keep='first')[['sku', 'categorie', 'sous_categorie', 'marque']]

    v = tous('ventes')
    v['sku'] = v.sku.map(lambda x: mp.get(x, x))
    v['quantite'] = num(v.quantite)
    v['prix'] = num(v.prix_unitaire)
    v['remise'] = num(v.remise_pct)
    v['date'] = pd.to_datetime(v.date_commande)
    v['an'] = v.date.dt.year
    v = v.merge(pc, on='sku', how='left')

    r = tous('retours')
    r['sku'] = r.sku.map(lambda x: mp.get(x, x))
    r['quantite'] = num(r.quantite)
    MOT = {
        'DEF': 'DEF', 'DEFECT': 'DEF', 'Défectueux': 'DEF', '01': 'DEF',
        'NCD': 'NCD', 'Non conforme': 'NCD', '02': 'NCD',
        'ABI': 'ABI', 'Colis endommagé': 'ABI', '03': 'ABI',
        'RET': 'RET', 'Rétractation': 'RET', '04': 'RET',
        'ERR': 'ERR', 'Erreur commande': 'ERR', '05': 'ERR',
    }
    r['motif'] = r.motif.map(MOT)
    r['num_ligne'] = r.num_ligne.astype(str)
    rl = r.groupby(['id_commande', 'num_ligne']).agg(qr=('quantite', 'sum')).reset_index()
    v = v.merge(rl, on=['id_commande', 'num_ligne'], how='left').fillna({'qr': 0})

    g = v.groupby('an').agg(unites=('quantite', 'sum'), ret=('qr', 'sum'), cmd=('id_commande', 'nunique'))
    g['taux_retour'] = (100 * g.ret / g.unites).round(1)

    pem24 = v[(v.an == 2024) & (v.categorie == 'Petit électroménager')]
    pem25 = v[(v.an == 2025) & (v.categorie == 'Petit électroménager')]
    bld_f03 = v[(v.sku == 'PEM-BLD-600') & (v.date < '2025-03-01')]
    bld_f07 = v[(v.sku == 'PEM-BLD-600') & (v.date >= '2025-03-01')]

    l = tous('livraisons', 'jsonl').drop_duplicates(['id_commande', 'evenement', 'horodatage'])
    l['ts'] = pd.to_datetime(l.horodatage.str[:19])
    liv = l[l.evenement == 'livre'].copy()
    liv['a_temps'] = (liv.ts.dt.normalize() <= pd.to_datetime(liv.date_promise)).astype(int)
    vil = pd.read_csv(f'{S}/referentiels/villes.csv').set_index('ville').region
    cmd = v.drop_duplicates('id_commande')[['id_commande', 'ville_livraison', 'date']]
    liv = liv.merge(cmd, on='id_commande')
    liv['region'] = liv.ville_livraison.map(vil)
    otd_sud_24 = round(100 * liv[(liv.region == 'Sud') & (liv.date >= '2024-07-01') & (liv.date < '2025-01-01')].a_temps.mean(), 1)
    otd_sud_25 = round(100 * liv[(liv.region == 'Sud') & (liv.date >= '2025-07-01') & (liv.date < '2026-01-01')].a_temps.mean(), 1)

    a = tous('avis', 'jsonl').drop_duplicates(['id_commande', 'sku', 'texte'])
    a['n5'] = num(a.note) * 5 / num(a.echelle)
    a['an'] = pd.to_datetime(a.date_avis).dt.year
    note24 = round(a[a.an == 2024].n5.mean(), 2)
    note25 = round(a[a.an == 2025].n5.mean(), 2)

    n = tous('nps')
    n['score'] = num(n.score)
    n['an'] = pd.to_datetime(n.date_reponse).dt.year
    nps_fn = lambda s: round(100 * ((s >= 9).mean() - (s <= 6).mean()), 1)
    nps24, nps25 = nps_fn(n[n.an == 2024].score), nps_fn(n[n.an == 2025].score)

    t = tous('tickets')
    iso = t.date_ouverture.str.contains('T', na=False)
    ouv = pd.to_datetime(t.date_ouverture.where(iso), format='%Y-%m-%dT%H:%M:%S', errors='coerce').fillna(
        pd.to_datetime(t.date_ouverture.where(~iso), format='%d/%m/%Y %H:%M', errors='coerce')
    )
    t['an'] = ouv.dt.year
    t100_24 = round(100 * (t.an == 2024).sum() / g.loc[2024, 'cmd'], 1)
    t100_25 = round(100 * (t.an == 2025).sum() / g.loc[2025, 'cmd'], 1)

    attendus = [
        ('Unités vendues 2024', int(g.loc[2024, 'unites']), 92166),
        ('Commandes 2024', int(g.loc[2024, 'cmd']), 59835),
        ('Unités vendues 2025', int(g.loc[2025, 'unites']), 102195),
        ('Commandes 2025', int(g.loc[2025, 'cmd']), 66140),
        ('Taux retour 2024 (%)', float(g.loc[2024, 'taux_retour']), 5.2),
        ('Taux retour 2025 (%)', float(g.loc[2025, 'taux_retour']), 6.8),
        ('Taux retour PEM 2024 (%)', round(100 * pem24.qr.sum() / pem24.quantite.sum(), 1), 4.6),
        ('Taux retour PEM 2025 (%)', round(100 * pem25.qr.sum() / pem25.quantite.sum(), 1), 8.6),
        ('Blender 600 retours F03', int(bld_f03.qr.sum()), 311),
        ('Blender 600 taux F03 (%)', round(100 * bld_f03.qr.sum() / bld_f03.quantite.sum(), 1), 4.7),
        ('Blender 600 retours F07 (2025)', int(bld_f07.qr.sum()), 605),
        ('Blender 600 taux F07 (2025, %)', round(100 * bld_f07.qr.sum() / bld_f07.quantite.sum(), 1), 22.9),
        ('NPS 2024', float(nps24), 39.9),
        ('NPS 2025', float(nps25), 36.6),
        ('Note moyenne avis 2024', float(note24), 3.78),
        ('Note moyenne avis 2025', float(note25), 3.67),
        ('OTD Sud S2 2024 (%)', float(otd_sud_24), 91.1),
        ('OTD Sud S2 2025 (%)', float(otd_sud_25), 70.9),
        ('Tickets / 100 cmd 2024', float(t100_24), 8.4),
        ('Tickets / 100 cmd 2025', float(t100_25), 9.4),
    ]

    echecs = 0
    for lib, obt, att in attendus:
        ok = obt == att
        if not ok:
            echecs += 1
        print(f"[{'OK' if ok else 'KO'}] {lib:<34} : obtenu={obt} | attendu={att}")
    if echecs:
        sys.exit(1)
    print(f"\nQuality Gate 0 VALIDÉ : {len(attendus)}/{len(attendus)} repères officiels vérifiés.")


if __name__ == '__main__':
    verifier()
