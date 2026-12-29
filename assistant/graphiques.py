"""Lot 7.2 — Générateur de graphiques à la volée (Vega-Lite v5 validé + rendu Plotly interactif).

Applique des règles explicites :
  - Évolution temporelle -> courbe (`line` avec marqueurs)
  - Comparaison catégorielle -> barres (`bar`, horizontales si libellés longs, groupées si 2 axes)
  - Répartition en parts -> barres empilées à 100 %
  - Deux mesures croisées -> nuage de points (`scatter`)

Chaque graphique comporte un titre qui énonce la conclusion principale observée dans les données,
les axes accompagnés de leurs unités explicites, et la mention de la vue sémantique source.
"""
from typing import Any

import pandas as pd
import plotly.express as px

from assistant.schemas import MESURES_CATALOGUE, RequeteSemantique, SpecificationVegaLite
from bi.composants import BLUE, GREEN, NAVY, ORANGE, RED, fmt_fr


def _formuler_titre_conclusion(res_kpi: dict[str, Any]) -> str:
    df = pd.DataFrame(res_kpi["donnees"])
    mesure = res_kpi["mesure"]
    lib = res_kpi["libelle"]
    unite = res_kpi["unite"]
    axes = res_kpi["axes"]
    if df.empty or mesure not in df.columns:
        return f"{lib} — Aucune donnée sur le périmètre filtré"

    df_num = df.dropna(subset=[mesure])
    if df_num.empty:
        return f"{lib} — Périmètre sélectionné"

    if axes and axes[0] in {"mois", "semaine", "trimestre", "semestre", "annee"}:
        ax0 = axes[0]
        debut_v = float(df_num[mesure].iloc[0])
        fin_v = float(df_num[mesure].iloc[-1])
        max_row = df_num.loc[df_num[mesure].idxmax()]
        min_row = df_num.loc[df_num[mesure].idxmin()]
        if len(axes) >= 2:
            ax1 = axes[1]
            pire = max_row if mesure not in {"nps", "note_moyenne_avis", "taux_livraison_a_temps"} else min_row
            val_p = fmt_fr(float(pire[mesure]), 1, f" {unite}" if unite == "%" else f" {unite}")
            return f"{lib} : écart marqué sur « {pire[ax1]} » ({val_p} en {pire[ax0]})"
        var = fin_v - debut_v
        sens = "progresse" if var >= 0 else "recule"
        return f"{lib} : {sens} de {fmt_fr(debut_v, 1)} à {fmt_fr(fin_v, 1)} {unite}"

    if axes:
        ax0 = axes[0]
        cible_haute = mesure in {"nps", "note_moyenne_avis", "taux_livraison_a_temps", "ca_net_dh", "unites_vendues"}
        extreme = df_num.loc[df_num[mesure].idxmin()] if cible_haute else df_num.loc[df_num[mesure].idxmax()]
        v_str = fmt_fr(float(extreme[mesure]), 1)
        return f"{lib} : « {extreme[ax0]} » se distingue à {v_str} {unite}"

    return f"{lib} : {fmt_fr(float(df_num[mesure].iloc[0]), 1)} {unite}"


def generer_spec_et_figure(req: RequeteSemantique, res_kpi: dict[str, Any]) -> tuple[dict[str, Any] | None, Any | None]:
    """Construit et valide la spécification Vega-Lite v5 + génère la figure Plotly correspondante."""
    donnees = res_kpi.get("donnees", [])
    axes = res_kpi.get("axes", [])
    mesure = res_kpi["mesure"]
    if req.type_graphique == "aucun" or not donnees or not axes:
        return None, None

    df = pd.DataFrame(donnees)
    titre = _formuler_titre_conclusion(res_kpi)
    info_m = MESURES_CATALOGUE[mesure]
    label_y = info_m["libelle"]
    source_txt = f"Source : {res_kpi['source']} (couche sémantique certifiée NovaDar)"
    x_field = axes[0]
    color_field = axes[1] if len(axes) >= 2 else None

    # Mapping du type Vega-Lite
    est_temp = x_field in {"mois", "semaine"}
    vega_mark: Any = {"type": "line", "point": True} if req.type_graphique == "courbe" else "bar"
    if req.type_graphique == "nuage_points":
        vega_mark = "point"

    encoding: dict[str, Any] = {
        "x": {
            "field": x_field,
            "type": "temporal" if est_temp else "ordinal",
            "title": x_field.replace("_", " ").capitalize(),
        },
        "y": {
            "field": mesure,
            "type": "quantitative",
            "title": label_y,
        },
    }
    if req.type_graphique == "barres_empilees_100":
        encoding["y"]["stack"] = "normalize"
    if color_field:
        encoding["color"] = {"field": color_field, "type": "nominal", "title": color_field.capitalize()}

    spec_brute = {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        "title": titre,
        "data": {"name": "resultat_requete_semantique", "values": donnees},
        "mark": vega_mark,
        "encoding": encoding,
        "usermeta": {"source": source_txt, "type_regle": req.type_graphique},
    }
    # Validation Pydantic obligatoire avant tout affichage
    spec_validee = SpecificationVegaLite(**spec_brute).model_dump(by_alias=True)

    # Rendu interactif Plotly harmonisé avec les tableaux de bord
    palette = [NAVY, ORANGE, RED, BLUE, GREEN, "#64748B", "#7C3AED"]
    if req.type_graphique == "courbe":
        fig = px.line(
            df, x=x_field, y=mesure, color=color_field, markers=True,
            color_discrete_sequence=palette, title=titre,
            labels={mesure: label_y, x_field: x_field.replace("_", " ").capitalize()},
        )
    elif req.type_graphique == "nuage_points" and req.mesure_secondaire and req.mesure_secondaire in df.columns:
        m2 = req.mesure_secondaire
        fig = px.scatter(
            df, x=mesure, y=m2, text=x_field, color_discrete_sequence=[NAVY],
            title=titre, labels={mesure: label_y, m2: MESURES_CATALOGUE[m2]["libelle"]},
        )
        fig.update_traces(textposition="top center", marker=dict(size=11))
    elif req.type_graphique == "barres_empilees_100":
        col_grp = color_field or x_field
        if color_field:
            tot = df.groupby(x_field)[mesure].transform("sum")
            df["_part_pct"] = (df[mesure] * 100.0 / tot).round(1)
            fig = px.bar(
                df, x=x_field, y="_part_pct", color=col_grp, barmode="stack",
                text_auto=".1f", color_discrete_sequence=palette, title=titre,
                labels={"_part_pct": f"Part de {label_y} (%)"},
            )
        else:
            df["_part_pct"] = (df[mesure] * 100.0 / max(df[mesure].sum(), 1)).round(1)
            df["_tout"] = "Répartition (100 %)"
            fig = px.bar(
                df, x="_tout", y="_part_pct", color=x_field, barmode="stack",
                text_auto=".1f", color_discrete_sequence=palette, title=titre,
                labels={"_part_pct": "Répartition (%)", "_tout": ""},
            )
    elif req.type_graphique == "barres_groupees" and color_field:
        df[color_field] = df[color_field].astype(str)
        fig = px.bar(
            df, x=x_field, y=mesure, color=color_field, barmode="group",
            text_auto=".1f", color_discrete_sequence=palette, title=titre,
            labels={mesure: label_y, x_field: x_field.replace("_", " ").capitalize()},
        )
    else:
        horiz = len(df) > 5 or df[x_field].astype(str).str.len().max() > 14
        if horiz:
            df_s = df.sort_values(mesure, ascending=True)
            fig = px.bar(
                df_s, x=mesure, y=x_field, orientation="h",
                text_auto=".1f", color_discrete_sequence=[NAVY], title=titre,
                labels={mesure: label_y, x_field: ""},
            )
        else:
            fig = px.bar(
                df, x=x_field, y=mesure,
                text_auto=".1f", color_discrete_sequence=[NAVY], title=titre,
                labels={mesure: label_y, x_field: x_field.replace("_", " ").capitalize()},
            )

    fig.update_layout(
        height=390,
        margin=dict(t=52, b=45),
        annotations=[dict(
            text=source_txt, showarrow=False, xref="paper", yref="paper",
            x=0, y=-0.16, font=dict(size=11, color="#64748B"),
        )],
    )
    return spec_validee, fig
