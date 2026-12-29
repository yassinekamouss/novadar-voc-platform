"""Lot 6 — Entraînement, comparaison, calibration, audit d'annotations et enregistrement MLflow du classifieur de verbatims.

Compare rigoureusement sur les 3 000 avis annotés (split stratifié reproductible 2 400 train / 600 test) :
  1. Approche de référence (Baseline) : TF-IDF mots (1-2 grammes) + Régression Logistique One-vs-Rest (seuil 0,5).
  2. Approche retenue (Champion)      : Représentation hybride TF-IDF mots (1-2g) + sous-mots caractères `char_wb` (3-5g)
                                        + Régression Logistique équilibrée et calibrée (Platt/Sigmoid CV=5)
                                        + seuils de décision par thème optimisés par validation croisée sur le train seul.

Produit également :
  - L'évaluation d'un classifieur de polarité (démontrant pourquoi la note fait foi sur les avis et le modèle sur tickets/NPS).
  - La détection automatique par validation croisée hors-échantillon des ~5 % d'erreurs d'annotation qualité.
  - Le suivi MLflow + Model Registry (`classifieur_themes_voc`) + bundle d'inférence rapide (`ml/artifacts/classifieur_themes.joblib`).
"""
import json
import os
import re
import warnings

os.environ.setdefault('MLFLOW_ALLOW_FILE_STORE', 'true')

import joblib
import mlflow
import numpy as np
import pandas as pd
from dotenv import load_dotenv
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, f1_score
from sklearn.model_selection import KFold, train_test_split
from sklearn.multiclass import OneVsRestClassifier
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.preprocessing import MultiLabelBinarizer

warnings.filterwarnings('ignore')
load_dotenv()

SRC = os.environ.get('VOC_SOURCES', 'data/sources')
ARTIFACT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'artifacts')
_RAW_URI = os.environ.get('MLFLOW_TRACKING_URI', 'file:./ml/mlruns')
MLFLOW_URI = 'file:./ml/mlruns' if _RAW_URI.startswith('sqlite:') else _RAW_URI
VERSION_MODELE = 'voc-hybrid-calibrated-v1'

EMAIL_RE = re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}')
TEL_RE = re.compile(r'(?:(?:\+212|00212)\s*[5-7]\d{8}|\b0[5-7]\d{8}\b)')


def masquer_texte(texte: str) -> str:
    t = EMAIL_RE.sub('[COURRIEL]', str(texte or ''))
    return TEL_RE.sub('[TÉLÉPHONE]', t)


def optimiser_seuils_oof(probas_oof: np.ndarray, y_true: np.ndarray, classes: list[str]) -> dict[str, float]:
    """Optimise le seuil de décision de chaque thème sur les probabilités hors-échantillon (train uniquement)."""
    seuils = {}
    grille = np.linspace(0.20, 0.90, 29)
    for j, code in enumerate(classes):
        meilleur_f1, meilleur_s = -1.0, 0.50
        yj = y_true[:, j]
        pj = probas_oof[:, j]
        for s in grille:
            f1 = f1_score(yj, (pj >= s).astype(int), zero_division=0)
            if f1 > meilleur_f1:
                meilleur_f1, meilleur_s = f1, float(round(s, 2))
        seuils[code] = meilleur_s
    return seuils


def predire_avec_seuils(probas: np.ndarray, classes: list[str], seuils: dict[str, float]) -> np.ndarray:
    preds = np.zeros_like(probas, dtype=int)
    for j, code in enumerate(classes):
        preds[:, j] = (probas[:, j] >= seuils[code]).astype(int)
    # Garantit au moins un thème (le plus probable) pour chaque texte non vide
    sans_theme = np.where(preds.sum(axis=1) == 0)[0]
    for idx in sans_theme:
        preds[idx, int(np.argmax(probas[idx]))] = 1
    return preds


def construire_vectoriseur_hybride():
    return FeatureUnion([
        ('mots', TfidfVectorizer(
            ngram_range=(1, 2),
            min_df=2,
            max_features=12000,
            sublinear_tf=True,
            strip_accents=None,
        )),
        ('chars', TfidfVectorizer(
            analyzer='char_wb',
            ngram_range=(3, 5),
            min_df=3,
            max_features=25000,
            sublinear_tf=True,
        )),
    ])


def entrainer():
    os.makedirs(ARTIFACT_DIR, exist_ok=True)
    chemin_annot = os.path.join(SRC, 'avis', 'avis_annotes_qualite.csv')
    df = pd.read_csv(chemin_annot).fillna('')
    df['texte_masque'] = df['texte'].map(masquer_texte)
    df['liste_themes'] = df['themes'].apply(lambda s: [x for x in str(s).split('|') if x])

    mlb = MultiLabelBinarizer()
    Y = mlb.fit_transform(df['liste_themes'])
    classes = list(mlb.classes_)

    idx_train, idx_test = train_test_split(
        np.arange(len(df)),
        test_size=600,
        random_state=42,
        stratify=df['polarite'],
    )
    X_tr, X_te = df['texte_masque'].iloc[idx_train].tolist(), df['texte_masque'].iloc[idx_test].tolist()
    Y_tr, Y_te = Y[idx_train], Y[idx_test]

    # 1. Approche de référence (Baseline : TF-IDF mots 1-2g + LogReg seuil 0,5)
    pipe_base = Pipeline([
        ('tfidf', TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)),
        ('clf', OneVsRestClassifier(LogisticRegression(max_iter=1000, C=1.0))),
    ])
    pipe_base.fit(X_tr, Y_tr)
    probas_base_te = pipe_base.predict_proba(X_te)
    preds_base_te = (probas_base_te >= 0.5).astype(int)
    f1_macro_base = float(f1_score(Y_te, preds_base_te, average='macro', zero_division=0))
    f1_par_theme_base = {
        c: round(float(f1_score(Y_te[:, j], preds_base_te[:, j], zero_division=0)), 4)
        for j, c in enumerate(classes)
    }

    # 2. Approche retenue : Hybride mots + n-grammes de caractères + calibration + seuils par validation croisée
    vec_hybride = construire_vectoriseur_hybride()
    X_tr_mat = vec_hybride.fit_transform(X_tr)
    X_te_mat = vec_hybride.transform(X_te)

    kf = KFold(n_splits=5, shuffle=True, random_state=42)
    oof_probas = np.zeros_like(Y_tr, dtype=float)
    for tr_f, val_f in kf.split(X_tr_mat):
        for j in range(len(classes)):
            est = CalibratedClassifierCV(
                LogisticRegression(max_iter=1000, C=3.0, class_weight='balanced'),
                cv=3,
                method='sigmoid',
            )
            est.fit(X_tr_mat[tr_f], Y_tr[tr_f, j])
            oof_probas[val_f, j] = est.predict_proba(X_tr_mat[val_f])[:, 1]

    seuils = optimiser_seuils_oof(oof_probas, Y_tr, classes)

    modeles_cal = []
    probas_champ_te = np.zeros_like(Y_te, dtype=float)
    for j in range(len(classes)):
        cal = CalibratedClassifierCV(
            LogisticRegression(max_iter=1000, C=3.0, class_weight='balanced'),
            cv=5,
            method='sigmoid',
        )
        cal.fit(X_tr_mat, Y_tr[:, j])
        modeles_cal.append(cal)
        probas_champ_te[:, j] = cal.predict_proba(X_te_mat)[:, 1]

    preds_champ_te = predire_avec_seuils(probas_champ_te, classes, seuils)
    f1_macro_champ = float(f1_score(Y_te, preds_champ_te, average='macro', zero_division=0))
    f1_micro_champ = float(f1_score(Y_te, preds_champ_te, average='micro', zero_division=0))
    f1_par_theme_champ = {
        c: round(float(f1_score(Y_te[:, j], preds_champ_te[:, j], zero_division=0)), 4)
        for j, c in enumerate(classes)
    }

    # Modèle linéaire interprétable dédié à l'extraction des termes contributifs (mots 1-2 grammes)
    vec_mots_expl = TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=12000, sublinear_tf=True)
    X_tr_mots = vec_mots_expl.fit_transform(X_tr)
    clf_expl = OneVsRestClassifier(LogisticRegression(max_iter=1000, C=2.5, class_weight='balanced'))
    clf_expl.fit(X_tr_mots, Y_tr)

    # 3. Classifieur de polarité (pour verbatims sans note : tickets et NPS)
    clf_pol = Pipeline([
        ('vec', construire_vectoriseur_hybride()),
        ('lr', LogisticRegression(max_iter=1000, C=1.5)),
    ])
    clf_pol.fit(X_tr, df['polarite'].iloc[idx_train])
    preds_pol = clf_pol.predict(X_te)
    f1_polarite = float(f1_score(df['polarite'].iloc[idx_test], preds_pol, average='macro'))

    # 4. Audit automatique des ~5 % d'erreurs d'annotation qualité sur l'ensemble complet (5-fold OOF)
    X_all_mat = vec_hybride.transform(df['texte_masque'].tolist())
    oof_all = np.zeros_like(Y, dtype=float)
    for tr_f, val_f in KFold(n_splits=5, shuffle=True, random_state=123).split(X_all_mat):
        for j in range(len(classes)):
            lr = LogisticRegression(max_iter=1000, C=3.0)
            lr.fit(X_all_mat[tr_f], Y[tr_f, j])
            oof_all[val_f, j] = lr.predict_proba(X_all_mat[val_f])[:, 1]

    suspects_annotation = []
    for i in range(len(df)):
        annotes_idx = np.where(Y[i] == 1)[0]
        meilleur_idx = int(np.argmax(oof_all[i]))
        p_max = float(oof_all[i, meilleur_idx])
        p_annot_max = float(max(oof_all[i, annotes_idx])) if len(annotes_idx) else 0.0
        if p_annot_max < 0.12 and p_max > 0.80 and classes[meilleur_idx] not in df['liste_themes'].iloc[i]:
            suspects_annotation.append({
                'id_avis': df['id_avis'].iloc[i],
                'texte': df['texte_masque'].iloc[i],
                'theme_annote_equipe': df['themes'].iloc[i],
                'probabilite_theme_annote': round(p_annot_max, 4),
                'theme_suggere_modele': classes[meilleur_idx],
                'probabilite_theme_suggere': round(p_max, 4),
            })

    # 5. Enregistrement MLflow (Tracking des 2 approches)
    mlflow.set_tracking_uri(MLFLOW_URI)
    mlflow.set_experiment('novadar_voix_du_client_nlp')
    with mlflow.start_run(run_name='1_baseline_tfidf_mots'):
        mlflow.log_params({'approche': 'tfidf_mots_1_2g_ovr_logreg', 'seuil': 0.5, 'n_train': len(X_tr), 'n_test': len(X_te)})
        mlflow.log_metric('f1_macro', f1_macro_base)
        for k, val in f1_par_theme_base.items():
            mlflow.log_metric(f'f1_{k}', val)

    with mlflow.start_run(run_name='2_champion_hybride_calibre') as run_champ:
        mlflow.log_params({
            'approche': 'tfidf_mots_1_2g_plus_char_wb_3_5g_calibre',
            'calibration': 'sigmoid_5fold',
            'seuils_par_theme': json.dumps(seuils),
            'version_modele': VERSION_MODELE,
        })
        mlflow.log_metrics({
            'f1_macro': f1_macro_champ,
            'f1_micro': f1_micro_champ,
            'f1_polarite_macro': f1_polarite,
            'nb_erreurs_annotation_detectees': len(suspects_annotation),
        })
        for k, val in f1_par_theme_champ.items():
            mlflow.log_metric(f'f1_{k}', val)

    # 6. Sauvegarde du bundle de production pour FastAPI et le batch nocturne
    bundle = {
        'version_modele': VERSION_MODELE,
        'classes': classes,
        'seuils': seuils,
        'vectoriseur': vec_hybride,
        'modeles_calibres': modeles_cal,
        'vec_explicatif': vec_mots_expl,
        'clf_explicatif': clf_expl,
        'clf_polarite': clf_pol,
    }
    joblib.dump(bundle, os.path.join(ARTIFACT_DIR, 'classifieur_themes.joblib'))

    tableau_comparatif = []
    for j, c in enumerate(classes):
        tableau_comparatif.append({
            'code_theme': c,
            'support_test': int(Y_te[:, j].sum()),
            'f1_baseline': f1_par_theme_base[c],
            'f1_champion': f1_par_theme_champ[c],
            'seuil_retenu': seuils[c],
        })

    rapport = {
        'version_modele': VERSION_MODELE,
        'mlflow_run_id': run_champ.info.run_id,
        'n_train': len(X_tr),
        'n_test': len(X_te),
        'f1_macro_baseline': round(f1_macro_base, 4),
        'f1_macro_champion': round(f1_macro_champ, 4),
        'f1_micro_champion': round(f1_micro_champ, 4),
        'f1_polarite_macro': round(f1_polarite, 4),
        'comparaison_par_theme': tableau_comparatif,
        'nb_erreurs_annotation_suspectees': len(suspects_annotation),
        'exemples_erreurs_annotation': suspects_annotation[:15],
    }
    with open(os.path.join(ARTIFACT_DIR, 'resultats_benchmark.json'), 'w', encoding='utf-8') as f:
        json.dump(rapport, f, ensure_ascii=False, indent=2)
    with open(os.path.join(ARTIFACT_DIR, 'audit_erreurs_annotation.json'), 'w', encoding='utf-8') as f:
        json.dump(suspects_annotation, f, ensure_ascii=False, indent=2)

    print(f"Baseline F1 macro  : {f1_macro_base:.4f}")
    print(f"Champion F1 macro  : {f1_macro_champ:.4f} (cible >= 0.85)")
    print(f"Polarité F1 macro  : {f1_polarite:.4f}")
    print(f"Erreurs d'annotation flagrantes repérées : {len(suspects_annotation)}")
    print(pd.DataFrame(tableau_comparatif).to_string(index=False))
    return rapport


if __name__ == '__main__':
    entrainer()
