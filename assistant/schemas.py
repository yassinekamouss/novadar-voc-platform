"""Contrats Pydantic stricts de la couche sémantique, des graphiques Vega-Lite et des traces de l'agent (Lot 7.1 & 7.2)."""
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

MESURES_CATALOGUE: dict[str, dict[str, str]] = {
    "taux_retour": {
        "unite": "%",
        "libelle": "Taux de retour (%)",
        "definition": "Unités retournées (rattachées à la date de vente) ÷ unités vendues × 100",
        "vue": "semantique.v_ventes_retours",
    },
    "taux_defaut": {
        "unite": "%",
        "libelle": "Taux de retour pour défaut (%)",
        "definition": "Unités retournées motif DEF ÷ unités vendues × 100",
        "vue": "semantique.v_ventes_retours",
    },
    "unites_vendues": {
        "unite": "unités",
        "libelle": "Unités vendues",
        "definition": "Somme des quantités commandées",
        "vue": "semantique.v_ventes_retours",
    },
    "unites_retournees": {
        "unite": "unités",
        "libelle": "Unités retournées",
        "definition": "Somme des quantités retournées rattachées à la vente",
        "vue": "semantique.v_ventes_retours",
    },
    "ca_net_dh": {
        "unite": "DH",
        "libelle": "Chiffre d'affaires net (DH)",
        "definition": "Somme du montant net après remise en DH",
        "vue": "semantique.v_ventes_retours",
    },
    "montant_rembourse_dh": {
        "unite": "DH",
        "libelle": "Montant remboursé (DH)",
        "definition": "Somme des remboursements financiers en DH",
        "vue": "semantique.v_retours_motifs",
    },
    "nps": {
        "unite": "pts",
        "libelle": "Net Promoter Score (NPS)",
        "definition": "(% Promoteurs [9-10] − % Détracteurs [0-6]) parmi les réponses",
        "vue": "semantique.v_nps",
    },
    "note_moyenne_avis": {
        "unite": "/5",
        "libelle": "Note moyenne des avis (/5)",
        "definition": "Somme des notes converties sur 5 ÷ nombre d'avis dédoublonnés",
        "vue": "semantique.v_avis",
    },
    "part_avis_negatifs": {
        "unite": "%",
        "libelle": "Part des avis négatifs (%)",
        "definition": "Avis de note ≤ 2/5 ÷ total des avis × 100",
        "vue": "semantique.v_avis",
    },
    "avis_negatifs_ponderes": {
        "unite": "avis",
        "libelle": "Avis négatifs pondérés",
        "definition": "Somme des poids 1/K des avis négatifs via la table de pont",
        "vue": "semantique.v_themes_avis",
    },
    "taux_livraison_a_temps": {
        "unite": "%",
        "libelle": "Livraisons à temps (%)",
        "definition": "Colis livrés au plus tard à la date promise ÷ colis livrés × 100",
        "vue": "semantique.v_livraisons",
    },
    "taux_colis_endommages": {
        "unite": "%",
        "libelle": "Colis endommagés (%)",
        "definition": "Colis livrés endommagés ÷ colis livrés × 100",
        "vue": "semantique.v_livraisons",
    },
    "tickets_pour_100_commandes": {
        "unite": "/100 cmd",
        "libelle": "Tickets pour 100 commandes",
        "definition": "Tickets ouverts ÷ commandes distinctes × 100",
        "vue": "semantique.v_pression_sav",
    },
    "delai_median_tickets_h": {
        "unite": "h",
        "libelle": "Délai médian de résolution (h)",
        "definition": "Médiane de (clôture − ouverture) en heures",
        "vue": "semantique.v_tickets",
    },
    "nb_tickets": {
        "unite": "tickets",
        "libelle": "Nombre de tickets SAV",
        "definition": "Nombre de tickets ouverts",
        "vue": "semantique.v_tickets",
    },
}

AXES_CATALOGUE = {
    "annee", "semestre", "trimestre", "mois", "semaine",
    "categorie", "sous_categorie", "produit", "fournisseur", "groupe_produit",
    "region", "ville", "canal", "segment_fidelite",
    "transporteur", "motif_retour", "theme", "source_avis", "categorie_ticket",
}

TYPES_GRAPHIQUE = {
    "aucun", "courbe", "barres", "barres_groupees", "barres_empilees_100", "nuage_points",
}


class RequeteSemantique(BaseModel):
    """Contrat JSON fermé produit à partir d'une question en langage naturel (aucun SQL autorisé)."""
    statut: Literal["valide", "ambigue", "refus_pii", "hors_catalogue", "documentaire"] = "valide"
    mode_analyse: Literal["kpi_direct", "explication_causes", "documentaire"] = "kpi_direct"
    mesure: str | None = None
    mesure_secondaire: str | None = None
    axes: list[str] = Field(default_factory=list)
    filtres: dict[str, Any] = Field(default_factory=dict)
    comparaison: str | None = None
    type_graphique: str = "aucun"
    message_utilisateur: str | None = None

    @model_validator(mode="after")
    def valider_contre_catalogue_ferme(self):
        if self.statut == "valide" and self.mode_analyse != "documentaire":
            if not self.mesure or self.mesure not in MESURES_CATALOGUE:
                raise ValueError(f"Mesure '{self.mesure}' absente du catalogue sémantique fermé.")
            if self.mesure_secondaire and self.mesure_secondaire not in MESURES_CATALOGUE:
                raise ValueError(f"Mesure secondaire '{self.mesure_secondaire}' hors catalogue.")
            for ax in self.axes:
                if ax not in AXES_CATALOGUE:
                    raise ValueError(f"Axe '{ax}' absent du catalogue sémantique fermé.")
        if self.type_graphique not in TYPES_GRAPHIQUE:
            self.type_graphique = "aucun"
        return self


class SpecificationVegaLite(BaseModel):
    """Validation structurelle d'une spécification Vega-Lite v5 avant rendu."""
    schema_url: str = Field(alias="$schema", default="https://vega.github.io/schema/vega-lite/v5.json")
    title: str = Field(..., min_length=5)
    data: dict[str, Any]
    mark: str | dict[str, Any]
    encoding: dict[str, Any]
    usermeta: dict[str, str]
