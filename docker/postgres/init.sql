-- =============================================================================
-- NovaDar "Voix du Client" — Entrepôt Décisionnel & Plateforme IA
-- Initialisation PostgreSQL 16 + pgvector + RBAC Moindre Privilège (Loi 09-08)
-- =============================================================================

-- 1. Rôle propriétaire du pipeline (Ingestion, dbt, MLOps, RAG)
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'voc_admin') THEN
        CREATE ROLE voc_admin LOGIN PASSWORD 'voc_pipeline_dev' CREATEDB;
    END IF;
END $$;

ALTER DATABASE novadar OWNER TO voc_admin;

-- 2. Extensions pour le RAG hybride (vectoriel + lexical plein texte)
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS unaccent;

-- 3. Schémas en couches isolées (Architecture de référence à 7 couches)
CREATE SCHEMA IF NOT EXISTS raw AUTHORIZATION voc_admin;
CREATE SCHEMA IF NOT EXISTS argent AUTHORIZATION voc_admin;
CREATE SCHEMA IF NOT EXISTS "or" AUTHORIZATION voc_admin;
CREATE SCHEMA IF NOT EXISTS semantique AUTHORIZATION voc_admin;
CREATE SCHEMA IF NOT EXISTS audit AUTHORIZATION voc_admin;
CREATE SCHEMA IF NOT EXISTS rag AUTHORIZATION voc_admin;

-- 4. Rôles de consultation au moindre privilège (zéro accès à raw, argent, or)
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'bi_lecteur') THEN
        CREATE ROLE bi_lecteur LOGIN PASSWORD 'voc_bi_readonly';
    END IF;
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'assistant_lecteur') THEN
        CREATE ROLE assistant_lecteur LOGIN PASSWORD 'voc_assistant_readonly';
    END IF;
    -- Rôles régionaux pour les responsables de magasins (filtrage SQL au niveau des lignes)
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'resp_nord') THEN
        CREATE ROLE resp_nord LOGIN PASSWORD 'voc_region_readonly';
    END IF;
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'resp_centre') THEN
        CREATE ROLE resp_centre LOGIN PASSWORD 'voc_region_readonly';
    END IF;
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'resp_fes_meknes') THEN
        CREATE ROLE resp_fes_meknes LOGIN PASSWORD 'voc_region_readonly';
    END IF;
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'resp_oriental') THEN
        CREATE ROLE resp_oriental LOGIN PASSWORD 'voc_region_readonly';
    END IF;
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'resp_sud') THEN
        CREATE ROLE resp_sud LOGIN PASSWORD 'voc_region_readonly';
    END IF;
END $$;

REVOKE ALL ON SCHEMA public FROM PUBLIC;
REVOKE CONNECT ON DATABASE novadar FROM PUBLIC;

GRANT CONNECT ON DATABASE novadar TO
    voc_admin, bi_lecteur, assistant_lecteur,
    resp_nord, resp_centre, resp_fes_meknes, resp_oriental, resp_sud;

GRANT USAGE ON SCHEMA semantique TO
    bi_lecteur, assistant_lecteur,
    resp_nord, resp_centre, resp_fes_meknes, resp_oriental, resp_sud;

GRANT USAGE ON SCHEMA rag TO assistant_lecteur;
GRANT USAGE ON SCHEMA audit TO bi_lecteur, assistant_lecteur;

-- 5. Tables transversales de gouvernance, d'audit ELT, de MLOps et de supervision Agent
SET ROLE voc_admin;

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

CREATE TABLE IF NOT EXISTS audit.publication (
    id SERIAL PRIMARY KEY,
    publie_le TIMESTAMP NOT NULL DEFAULT now(),
    date_donnees DATE,
    id_execution TEXT NOT NULL,
    statut TEXT NOT NULL CHECK (statut IN ('publiee', 'refusee')),
    message TEXT
);

CREATE TABLE IF NOT EXISTS audit.surveillance_modele (
    semaine DATE NOT NULL,
    flux TEXT NOT NULL,
    variable TEXT NOT NULL,
    psi REAL NOT NULL,
    seuil REAL NOT NULL DEFAULT 0.25,
    etat TEXT NOT NULL CHECK (etat IN ('stable', 'vigilance', 'derive_critique')),
    detail TEXT,
    calcule_le TIMESTAMP NOT NULL DEFAULT now(),
    PRIMARY KEY (semaine, flux, variable)
);

CREATE TABLE IF NOT EXISTS audit.journal_agent (
    id_execution UUID PRIMARY KEY,
    cree_le TIMESTAMP NOT NULL DEFAULT now(),
    role_utilisateur TEXT NOT NULL,
    mode_moteur TEXT NOT NULL,
    demande TEXT NOT NULL,
    requete_semantique JSONB,
    spec_graphique JSONB,
    etapes JSONB NOT NULL DEFAULT '[]'::jsonb,
    synthese TEXT,
    controle JSONB NOT NULL DEFAULT '{}'::jsonb,
    statut TEXT NOT NULL DEFAULT 'a_valider' CHECK (statut IN ('repondu', 'a_valider', 'validee', 'rejetee', 'refusee')),
    decision_humaine TEXT,
    commentaire_humain TEXT,
    valide_le TIMESTAMP
);

-- Table persistante de classification textuelle (alimentée chaque nuit par le pipeline NLP, reportée lors des bascules Bleu/Vert)
CREATE TABLE IF NOT EXISTS "or".fait_theme_verbatim (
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
);

-- Fonctions SECURITY DEFINER permettant à assistant_lecteur de journaliser sans aucun droit d'écriture direct sur les tables
CREATE OR REPLACE FUNCTION audit.enregistrer_execution_agent(
    p_id UUID,
    p_role TEXT,
    p_moteur TEXT,
    p_demande TEXT,
    p_req JSONB,
    p_spec JSONB,
    p_etapes JSONB,
    p_synthese TEXT,
    p_controle JSONB,
    p_statut TEXT
) RETURNS VOID
LANGUAGE plpgsql SECURITY DEFINER AS $$
BEGIN
    INSERT INTO audit.journal_agent (
        id_execution, role_utilisateur, mode_moteur, demande,
        requete_semantique, spec_graphique, etapes, synthese, controle, statut
    ) VALUES (
        p_id, p_role, p_moteur, p_demande,
        p_req, p_spec, p_etapes, p_synthese, p_controle, p_statut
    )
    ON CONFLICT (id_execution) DO UPDATE SET
        etapes = EXCLUDED.etapes,
        synthese = EXCLUDED.synthese,
        controle = EXCLUDED.controle,
        statut = EXCLUDED.statut;
END $$;

CREATE OR REPLACE FUNCTION audit.valider_note_agent(
    p_id UUID,
    p_decision TEXT,
    p_commentaire TEXT DEFAULT NULL
) RETURNS VOID
LANGUAGE plpgsql SECURITY DEFINER AS $$
BEGIN
    IF p_decision NOT IN ('validee', 'rejetee') THEN
        RAISE EXCEPTION 'Décision invalide : %', p_decision;
    END IF;
    UPDATE audit.journal_agent
    SET statut = p_decision,
        decision_humaine = p_decision,
        commentaire_humain = p_commentaire,
        valide_le = now()
    WHERE id_execution = p_id;
END $$;

GRANT EXECUTE ON FUNCTION audit.enregistrer_execution_agent(UUID, TEXT, TEXT, TEXT, JSONB, JSONB, JSONB, TEXT, JSONB, TEXT) TO assistant_lecteur;
GRANT EXECUTE ON FUNCTION audit.valider_note_agent(UUID, TEXT, TEXT) TO assistant_lecteur;

RESET ROLE;
