"""Extension Bonus (Section 10) — Optimisation sous contrainte du budget qualité 2026 (1 500 000 DH) par MILP.

Modélise l'allocation optimale de l'enveloppe de 1,5 MDH entre les actions du catalogue (A1 à A7) par programmation
linéaire en nombres entiers (`scipy.optimize.milp`), en maximisant un indice d'impact pondéré (retours évités +
redressement NPS Sud & Vitalis) sous contraintes de budget et de capacité physique.
"""
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

BUDGET_QUALITE_DH = 1_500_000


def optimiser_allocation_1_5_mdh(budget_dh: int = BUDGET_QUALITE_DH, imposer_double_cause: bool = True) -> dict:
    """Résout le programme linéaire en nombres entiers sur le catalogue d'actions NovaDar."""
    # Variables entières x = [n_A1_rappel, x_A2_controle_f07, n_A3_atlas_sud, x_A4_penalites_sahel, n_A5_fiches, x_A6_sav, n_A7_emballage]
    couts = np.array([420.0, 180_000.0, 9.0, 60_000.0, 350.0, 96_000.0, 6.0])
    # Gain marginal estimé en équivalent retours/détracteurs évités par unité engagée
    gains = np.array([
        0.165,    # A1 : évite ~70% d'un risque de panne ~23% + gain +6 pts NPS acheteur
        410.0,    # A2 : ramène le défaut F07 de ~20% à 8% sur les futurs lots annuels
        0.065,    # A3 : rétablit l'OTD Sud de 70,9% à >90% sur chaque colis Sud (~10 300 colis/an)
        110.0,    # A4 : plan de progrès SahelLog (+8 pts OTD non garanti)
        0.22,     # A5 : refonte fiches Maison & déco (-30% retours NCD)
        125.0,    # A6 : renfort temporaire SAV (-30% délai résolution)
        0.012,    # A7 : emballage renforcé GEM/PEM (-50% casse)
    ])

    ub = np.array([5351.0, 1.0, 10300.0, 1.0, 200.0, 1.0, 25000.0])  # 5 351 blenders F07 actifs prioritaires, 10 300 colis Sud/an
    lb = np.zeros(7)
    if imposer_double_cause:
        lb[1] = 1.0       # A2 contrôle réception F07 obligatoire
        lb[2] = 10300.0   # A3 couverture annuelle complète de la région Sud par AtlasExpress

    # Contraintes : (1) coût total <= budget ; (2) A3 et A4 mutuellement exclusifs sur la région Sud (A3/10300 + A4 <= 1)
    A_mat = np.vstack([
        couts,
        np.array([0.0, 0.0, 1.0 / 10300.0, 1.0, 0.0, 0.0, 0.0]),
    ])
    contraintes = LinearConstraint(A_mat, lb=[-np.inf, -np.inf], ub=[float(budget_dh), 1.0])
    integrality = np.ones(7)

    res = milp(c=-gains, integrality=integrality, bounds=Bounds(lb, ub), constraints=contraintes)
    x = np.round(res.x).astype(int)
    codes = ["A1", "A2", "A3", "A4", "A5", "A6", "A7"]
    cout_total = int(np.sum(x * couts))

    allocation = [
        {"code_action": codes[i], "quantite": int(x[i]), "cout_dh": int(x[i] * couts[i])}
        for i in range(7) if x[i] > 0
    ]
    return {
        "statut": "optimal" if res.success else "heuristique",
        "budget_plafond_dh": budget_dh,
        "cout_total_engage_dh": cout_total,
        "reliquat_dh": budget_dh - cout_total,
        "indice_impact_total": round(float(np.sum(x * gains)), 1),
        "allocation": allocation,
    }


if __name__ == "__main__":
    print("Option A (traiter les 2 causes racines) :", optimiser_allocation_1_5_mdh(imposer_double_cause=True))
    print("Option libre MILP                       :", optimiser_allocation_1_5_mdh(imposer_double_cause=False))
