"""Contrats de schémas et règles de contrôle à l'ingestion (Couche Bronze & Raw)."""

SCHEMAS = {
    # Flux transactionnels et retours d'expérience
    'ventes': [
        'id_commande', 'num_ligne', 'date_commande', 'id_client', 'canal',
        'magasin', 'ville_livraison', 'sku', 'quantite', 'prix_unitaire', 'remise_pct',
    ],
    'retours': [
        'id_retour', 'id_commande', 'num_ligne', 'sku', 'quantite',
        'date_retour', 'motif', 'montant',
    ],
    'livraisons': [
        'id_commande', 'transporteur', 'evenement', 'horodatage',
        'date_promise', 'etat_colis',
    ],
    'avis': [
        'id_avis', 'date_avis', 'source', 'id_commande', 'sku',
        'id_client', 'note', 'echelle', 'titre', 'texte',
    ],
    'avis_annotes': ['id_avis', 'texte', 'themes', 'polarite'],
    'nps': ['id_reponse', 'date_reponse', 'id_commande', 'id_client', 'score', 'verbatim'],
    'tickets': [
        'id_ticket', 'date_ouverture', 'date_cloture', 'id_client', 'id_commande',
        'canal', 'categorie', 'priorite', 'description', 'satisfaction', 'outil_source',
    ],
    # CRM
    'crm_clients': [
        'id_client', 'nom', 'prenom', 'email', 'telephone',
        'ville', 'date_creation', 'consentement_marketing',
    ],
    'crm_segments_fidelite': ['id_client', 'date_effet', 'segment'],
    # Référentiels
    'ref_produits': [
        'sku', 'ancien_code', 'libelle', 'categorie', 'sous_categorie',
        'marque', 'fournisseur', 'prix_catalogue', 'valide_depuis',
    ],
    'ref_fournisseurs': ['code_fournisseur', 'raison_sociale', 'pays'],
    'ref_transporteurs': ['transporteur', 'zones', 'delai_contractuel_j'],
    'ref_villes': ['ville', 'region', 'magasin'],
    'ref_motifs_retour': ['code_motif', 'libelle'],
    'ref_themes': ['code_theme', 'theme', 'libelle'],
    'ref_catalogue_actions': [
        'code_action', 'action', 'cout_unitaire_dh', 'unite', 'capacite', 'effet_estime',
    ],
    'ref_correspondance_articles': ['ancien_code', 'sku'],
}

# Colonnes optionnelles pouvant être absentes de certains enregistrements JSONL
COLONNES_OPTIONNELLES = {
    'livraisons': {'etat_colis'},
    'tickets': {'outil_source'},
}

# Correspondance de schéma pour le nouvel outil de tickets déployé le 02/02/2026
RENOMMAGE_TICKETS_V2 = {
    'ticket_id': 'id_ticket',
    'code_motif': 'categorie',
    'csat': 'satisfaction',
}

# Colonnes de repère temporel pour le suivi incrémental dans audit.etl_controle
COLONNES_REPERE = {
    'ventes': 'date_commande',
    'retours': 'date_retour',
    'livraisons': 'horodatage',
    'avis': 'date_avis',
    'nps': 'date_reponse',
    'tickets': 'date_ouverture',
}

# Flux quotidiens soumis au contrôle de chute brutale de volume (< 50 % de la moyenne des 30 derniers chargements)
FLUX_CONTROLE_VOLUME = {'ventes', 'tickets', 'livraisons'}
