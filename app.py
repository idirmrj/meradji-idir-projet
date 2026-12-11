"""Interface Streamlit de l'assistant CO2.

Lancement avec python -m streamlit run app.py (ollama serve doit tourner)
"""
import asyncio
import os
import uuid

import duckdb
import plotly.express as px
import requests
import streamlit as st

from agent import MODELE, run_agent
from viz import CSV_PATH, figure_dashboard

st.set_page_config(page_title="Assistant CO2", layout="wide")
st.title("Assistant CO2 par pays")
st.caption("Pose une question en français sur les émissions de CO2 (données Our World in Data, 1950 à 2025).")


def verifier_ollama():
    # renvoie un message d'erreur si ollama tourne pas ou si le modèle manque, sinon None
    try:
        modeles = requests.get("http://localhost:11434/api/tags", timeout=3).json()["models"]
    except Exception:
        return "Ollama ne répond pas. Lance `ollama serve` dans un terminal puis recharge la page."
    if not any(m["name"].startswith(MODELE) for m in modeles):
        return f"Le modèle {MODELE} n'est pas installé. Lance `ollama pull {MODELE}`."
    return None


# sans le csv propre rien ne marche donc on s'arrête direct
if not os.path.exists(CSV_PATH):
    st.error("Fichier data/co2_clean.csv introuvable, exécute d'abord le notebook (section Nettoyage).")
    st.stop()

erreur = verifier_ollama()
if erreur:
    st.error(erreur)

# init de la session, un thread_id par conversation pour la mémoire de l'agent
if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())
    st.session_state.historique = []   # liste de (role, texte, etapes)
    st.session_state.pays_graphique = "France"

chat, graphiques = st.columns([3, 2])

# colonne de gauche le chat
with chat:
    # on réaffiche tout l'historique à chaque rerun
    for role, texte, etapes in st.session_state.historique:
        with st.chat_message(role):
            st.markdown(texte)
            if etapes:
                with st.expander(f"Tools appelés ({len(etapes)})"):
                    for e in etapes:
                        st.markdown(f"**{e['tool']}** `{e['args']}`")
                        st.text(e["resultat"][:600])

    question = st.chat_input("Pose ta question sur le CO2", disabled=bool(erreur))
    if question:
        st.session_state.historique.append(("user", question, []))
        with st.chat_message("user"):
            st.markdown(question)

        with st.chat_message("assistant"):
            with st.spinner("L'agent réfléchit et appelle ses tools..."):
                try:
                    reponse, etapes = asyncio.run(run_agent(question, st.session_state.thread_id))
                except Exception as e:
                    # message clair si l'agent ou le serveur mcp plante
                    reponse = (f"Erreur, l'agent ou le serveur MCP n'a pas pu répondre ({e}). "
                               "Vérifie qu'Ollama tourne et que mcp_co2_server.py se lance seul.")
                    etapes = []
            st.markdown(reponse)
        st.session_state.historique.append(("assistant", reponse, etapes))

        # si l'agent a fait un dashboard on l'affiche à droite pour ce pays
        for e in etapes:
            if e["tool"] == "make_dashboard":
                st.session_state.pays_graphique = e["args"].get("pays", "France")
        st.rerun()

    if st.button("Nouvelle conversation"):
        del st.session_state["thread_id"]
        st.rerun()

# colonne de droite les graphiques
with graphiques:
    st.subheader("Graphiques")

    # graphique 1 top 10 de l'année choisie, requête paramétrée
    annee = st.slider("Année du classement", 1950, 2025, 2024)
    top = duckdb.execute(
        """SELECT country, co2 FROM read_csv_auto(?) WHERE type = 'pays' AND year = ?
           ORDER BY co2 DESC LIMIT 10""", [CSV_PATH, annee]).df()
    fig_top = px.bar(top.sort_values("co2"), x="co2", y="country", orientation="h",
                     title=f"10 plus gros émetteurs en {annee} (Mt CO2)",
                     labels={"co2": "Mt CO2", "country": ""}, template="plotly_white")
    st.plotly_chart(fig_top, width="stretch")

    # graphique 2 dashboard du dernier pays demandé à l'agent
    pays = st.session_state.pays_graphique
    try:
        st.plotly_chart(figure_dashboard(pays), width="stretch")
        st.caption("Ce dashboard suit le dernier pays pour lequel tu as demandé un graphique à l'agent.")
    except ValueError as e:
        st.warning(str(e))
