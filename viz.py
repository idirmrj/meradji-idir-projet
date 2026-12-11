"""Tool local make_dashboard, fait un dashboard Plotly pour un pays.

Tool LangChain (@tool) qui tourne dans le processus de l'agent,
pas dans le serveur MCP.
"""
import os

import duckdb
import plotly.graph_objects as go
from langchain_core.tools import tool
from plotly.subplots import make_subplots

DOSSIER = os.path.dirname(os.path.abspath(__file__))
CSV_PATH = os.path.join(DOSSIER, "data", "co2_clean.csv")
SORTIE_HTML = os.path.join(DOSSIER, "assets", "dashboard.html")

COULEURS = {"coal_co2": "#4a4a4a", "oil_co2": "#c0392b", "gas_co2": "#2980b9", "cement_co2": "#95a5a6"}
NOMS = {"coal_co2": "Charbon", "oil_co2": "Pétrole", "gas_co2": "Gaz", "cement_co2": "Ciment"}


def charger(pays, debut, fin):
    # lignes du pays et du monde sur la période, requête paramétrée comme dans le serveur
    return duckdb.execute(
        """SELECT country, year, co2, co2_per_capita, coal_co2, oil_co2, gas_co2, cement_co2
           FROM read_csv_auto(?) WHERE country IN (?, 'World') AND year BETWEEN ? AND ?
           ORDER BY year""",
        [CSV_PATH, pays, debut, fin],
    ).df()


def figure_dashboard(pays, debut=1990, fin=2025):
    # construit la figure, utilisée par le tool et par l'app streamlit
    df = charger(pays, debut, fin)
    d_pays = df[df["country"] == pays]
    d_monde = df[df["country"] == "World"]
    if d_pays.empty:
        raise ValueError(f"Aucune donnée pour « {pays} » entre {debut} et {fin}.")

    # 3 graphiques, un grand en haut et deux en bas
    fig = make_subplots(
        rows=2, cols=2,
        specs=[[{"colspan": 2}, None], [{}, {}]],
        subplot_titles=(
            f"{pays}, émissions de CO2 par source (Mt)",
            f"CO2 par habitant, {pays} et moyenne mondiale (t)",
            f"Part de {pays} dans le total mondial (%)",
        ),
        vertical_spacing=0.14,
    )

    # graphe 1 aires empilées par source
    for col in ["coal_co2", "oil_co2", "gas_co2", "cement_co2"]:
        fig.add_trace(go.Scatter(x=d_pays["year"], y=d_pays[col], name=NOMS[col], stackgroup="sources",
                                 line=dict(width=0.5, color=COULEURS[col])), row=1, col=1)

    # graphe 2 par habitant du pays comparé au monde
    fig.add_trace(go.Scatter(x=d_pays["year"], y=d_pays["co2_per_capita"], name=pays,
                             line=dict(color="#c0392b", width=2.5)), row=2, col=1)
    fig.add_trace(go.Scatter(x=d_monde["year"], y=d_monde["co2_per_capita"], name="Monde",
                             line=dict(color="#7f8c8d", width=2, dash="dash")), row=2, col=1)

    # graphe 3 part mondiale calculée ici, pays divisé par monde la même année
    fusion = d_pays.merge(d_monde[["year", "co2"]], on="year", suffixes=("", "_monde"))
    fig.add_trace(go.Bar(x=fusion["year"], y=fusion["co2"] / fusion["co2_monde"] * 100,
                         name="Part mondiale", marker_color="#2980b9", showlegend=False), row=2, col=2)

    fig.update_layout(template="plotly_white", height=750, title=f"Dashboard CO2 {pays} ({debut}-{fin})",
                      legend=dict(orientation="h", y=-0.08))
    return fig


@tool
def make_dashboard(pays: str, debut: int = 1990, fin: int = 2025) -> str:
    """Crée un dashboard graphique (3 graphiques Plotly) pour un pays et l'enregistre en HTML.
    À appeler quand l'utilisateur demande un graphique, un dashboard ou une visualisation.

    Args:
        pays: nom exact du pays en anglais
        debut: première année (>= 1950)
        fin: dernière année (<= 2025)
    """
    try:
        fig = figure_dashboard(pays, debut, fin)

        # on sauvegarde en html, plotly charge en ligne pour garder un fichier leger
        os.makedirs(os.path.dirname(SORTIE_HTML), exist_ok=True)
        fig.write_html(SORTIE_HTML, include_plotlyjs="cdn")

        # on renvoie les vrais chiffres une annee sur 10 plus la derniere
        # sinon le llm decrit le graphique en inventant les valeurs
        d = charger(pays, debut, fin)
        d_pays = d[d["country"] == pays].dropna(subset=["co2"])
        monde = d[d["country"] == "World"].set_index("year")["co2"]
        derniere = d_pays["year"].max()
        resume = ""
        for _, l in d_pays[(d_pays["year"] % 10 == 0) | (d_pays["year"] == derniere)].iterrows():
            part = l["co2"] / monde[l["year"]] * 100
            resume += f"\n- {int(l['year'])} : {l['co2']:.0f} Mt, {l['co2_per_capita']:.2f} t/hab, {part:.0f} % du mondial"
        return (f"Dashboard enregistré dans {SORTIE_HTML} (3 graphiques : sources, par habitant, part mondiale). "
                f"Chiffres réels pour {pays}, à citer tels quels :{resume}")
    except Exception as e:
        # on renvoie l'erreur en texte, l'agent la lira au lieu de planter
        return f"Erreur dans make_dashboard : {e}"
