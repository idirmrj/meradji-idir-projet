"""Agent ReAct (LangGraph) branché sur le serveur MCP co2 et le tool local make_dashboard.

Utilisé par le notebook et par app.py avec reponse, etapes = await run_agent(question, thread_id)
"""
import os
import re
import sys

from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import MemorySaver
from langgraph.prebuilt import create_react_agent

from viz import make_dashboard

DOSSIER = os.path.dirname(os.path.abspath(__file__))
SERVEUR = os.path.join(DOSSIER, "mcp_co2_server.py")

# correctif windows + jupyter vu en séance 3, les logs du serveur vont dans un fichier
try:
    import functools
    import langchain_mcp_adapters.sessions as _sessions
    from mcp.client.stdio import stdio_client
    _sessions.stdio_client = functools.partial(
        stdio_client, errlog=open(os.path.join(DOSSIER, "mcp_stderr.log"), "w"))
except Exception:
    pass

# qwen3 enchaîne mieux plusieurs tools que llama3.2 (justifié dans le README)
MODELE = "qwen3:8b"

SYSTEM_PROMPT = """Tu es un assistant d'analyse des émissions de CO2 par pays (données Our World in Data, 1950 à 2025).
Tu réponds toujours en français, de façon courte et claire.

Données disponibles dans les tools : CO2 total, CO2 par habitant, part du total mondial, population,
et émissions par source (charbon, pétrole, gaz, ciment). Tu n'as PAS le PIB, ni les autres gaz à effet de serre,
ni les années avant 1950 : si on te les demande, dis simplement que tu n'as pas cette donnée.

Ordre d'appel des tools :
1. Les noms de pays dans les données sont EN ANGLAIS. Traduis le nom du pays.
   Si tu n'es pas sûr du nom exact, appelle d'abord chercher_pays.
2. Appelle ensuite le tool de données adapté :
   - classement d'une année -> top_emetteurs
   - évolution dans le temps -> evolution_pays
   - charbon / pétrole / gaz / ciment -> sources_emissions
   - plusieurs pays à la fois -> comparer_pays
3. Appelle make_dashboard SEULEMENT si l'utilisateur demande un graphique, un dashboard ou une visualisation,
   et après avoir récupéré les chiffres avec un tool de données.

Règles strictes :
- N'invente JAMAIS un chiffre. Chaque nombre de ta réponse doit venir d'un résultat de tool.
- Si un tool renvoie une erreur ou "aucune donnée", dis-le honnêtement au lieu de deviner.
- Si la question ne porte pas sur les émissions de CO2, explique que tu ne couvres que ce sujet.
- Pour une question de suivi, reprends le contexte de la conversation (pays et indicateurs déjà cités).
- Unités : CO2 total en millions de tonnes (Mt), CO2 par habitant en tonnes (t/hab).
"""

# agent créé une seule fois puis réutilisé, la mémoire est dans le checkpointer
_agent = None


async def construire_agent():
    global _agent
    if _agent is None:
        # le client lance le serveur mcp en sous processus et parle avec lui en stdio
        # sys.executable pour utiliser le même python que l'agent
        client = MultiServerMCPClient({
            "co2": {"command": sys.executable, "args": [SERVEUR], "transport": "stdio"},
        })

        # tools du serveur mcp plus le tool local
        outils = await client.get_tools() + [make_dashboard]

        # ollama expose une api compatible openai, la clé est bidon
        llm = ChatOpenAI(model=MODELE, base_url="http://localhost:11434/v1",
                         api_key="ollama", temperature=0)

        _agent = create_react_agent(llm, outils, prompt=SYSTEM_PROMPT, checkpointer=MemorySaver())
    return _agent


def nettoyer(texte):
    # qwen3 met son raisonnement entre balises think, on l'enlève de la réponse
    return re.sub(r"<think>.*?</think>", "", texte or "", flags=re.DOTALL).strip()


def contenu_texte(contenu):
    # un résultat mcp peut arriver en liste de blocs texte, on recolle tout
    if isinstance(contenu, list):
        return "".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in contenu)
    return str(contenu)


async def run_agent(question: str, thread_id: str = "demo") -> tuple[str, list[dict]]:
    """Pose une question à l'agent, renvoie (reponse, etapes).
    etapes est la liste des tools appelés avec leurs arguments et leur résultat."""
    agent = await construire_agent()

    # même thread_id donc même conversation, recursion_limit pour éviter une boucle infinie
    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 15}
    resultat = await agent.ainvoke({"messages": [("user", question)]}, config)

    # on garde que les messages de ce tour, après la dernière question
    messages = resultat["messages"]
    debut = max(i for i, m in enumerate(messages) if m.type == "human")

    # on récupère chaque appel de tool puis on lui colle son résultat
    etapes = []
    for m in messages[debut:]:
        for appel in getattr(m, "tool_calls", None) or []:
            etapes.append({"tool": appel["name"], "args": appel["args"], "resultat": ""})
        if m.type == "tool":
            for e in etapes:
                if e["tool"] == m.name and not e["resultat"]:
                    e["resultat"] = contenu_texte(m.content)
                    break

    return nettoyer(messages[-1].content), etapes


if __name__ == "__main__":
    # petit test rapide en ligne de commande
    import asyncio
    rep, et = asyncio.run(run_agent("Quels sont les 5 plus gros émetteurs en 2024 ?"))
    print(et, "\n", rep)
