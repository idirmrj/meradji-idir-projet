# Assistant CO2 par pays

Assistant conversationnel qui répond en français à des questions sur les émissions de CO2 des pays du monde et les affiche en graphiques, via un serveur MCP, un agent ReAct LangGraph et une interface Streamlit.

**Auteur :** Idir Meradji, M2 IIA, Université Paris 8

**Lien vers le Git :** https://github.com/idirmrj/meradji-idir-projet.git

## 1. Jeu de données

| | |
|---|---|
| Nom | CO2 and Greenhouse Gas Emissions, Our World in Data |
| Source | https://github.com/owid/co2-data (récupéré le 11 décembre 2026) |
| Licence | CC BY 4.0 |
| Taille brute | 56 269 lignes x 79 colonnes, 1750 à 2025 |
| Après nettoyage | 16 465 lignes x 13 colonnes, 1950 à 2025, pays + monde, continents et UE |
| Colonnes principales | `country`, `year`, `population`, `co2` (Mt), `co2_per_capita` (t/hab), `share_global_co2` (%), `coal_co2`, `oil_co2`, `gas_co2`, `cement_co2` |

Détail des colonnes et des limites dans [`data/SOURCE.md`](data/SOURCE.md). Le nettoyage est expliqué étape par étape dans la section 4 du notebook.

**Pourquoi ce jeu :** sujet concret (climat), données agrégées sans aucune donnée personnelle, source reconnue (Global Carbon Project), et assez de colonnes pour poser des questions variées (classement, évolution, sources d'énergie, comparaison par habitant).

## 2. Questions auxquelles le projet répond

Utilisateur visé : un enseignant de lycée qui prépare un cours sur le climat et veut des chiffres fiables sans manipuler de tableur.

1. Quels pays émettent le plus de CO2 aujourd'hui, et quelle part du total mondial représentent-ils ?
2. La France a-t-elle réduit ses émissions depuis 1990, et quelles sources d'énergie ont baissé ?
3. Par habitant, un Français émet-il plus ou moins que la moyenne mondiale, un Chinois ou un Américain ?

## 3. Architecture

![Architecture](assets/architecture.png)

| Fichier | Rôle |
|---|---|
| `mcp_co2_server.py` | Serveur MCP (FastMCP du SDK `mcp`), 5 tools qui renvoient des `str`, lecture avec DuckDB et requêtes paramétrées |
| `viz.py` | Tool local `make_dashboard` (`@tool` LangChain), 3 graphiques Plotly enregistrés dans `assets/dashboard.html` |
| `agent.py` | Agent ReAct (`create_react_agent`), system prompt, mémoire `MemorySaver`, fonction `run_agent(question, thread_id)` |
| `app.py` | Interface Streamlit, chat avec historique et 2 graphiques |
| `notebooks/01_exploration.ipynb` | Exploration, nettoyage, tests des tools et de l'agent |

**Tools MCP :** `chercher_pays` (nom exact en anglais), `top_emetteurs` (classement d'une année), `evolution_pays` (évolution dans le temps), `sources_emissions` (charbon, pétrole, gaz, ciment), `comparer_pays` (plusieurs pays une même année).

**Chemin d'une question :** Streamlit envoie la question à `run_agent` ; l'agent envoie la question et la fiche des tools au LLM (Ollama) ; le LLM choisit un tool ; si c'est un tool MCP, le client l'appelle sur le serveur en JSON-RPC par stdio, le serveur interroge DuckDB et renvoie une chaîne ; le LLM rédige la réponse à partir de ce résultat ; si un graphique est demandé, `make_dashboard` est appelé localement et Streamlit affiche la figure.

**Modèle :** `llama3.2` via Ollama, le modèle demandé par le cahier des charges. J'ai d'abord testé `qwen3:8b`,
plus fiable pour enchaîner plusieurs tools, mais il ne tenait pas entièrement dans la mémoire de ma carte graphique
(47 % CPU / 53 % GPU) : jusqu'à 63 minutes pour une seule question. `llama3.2` répond en moins de 10 secondes ;
le system prompt et les docstrings des tools compensent sa plus faible capacité de raisonnement.

## 4. Installation

```bash
python -m venv .venv
# Windows : .venv\Scripts\activate    Mac / Linux : source .venv/bin/activate
pip install -r requirements.txt
ollama pull qwen3:8b
```

Les données nettoyées (`data/co2_clean.csv`) sont dans le dépôt. Pour repartir du fichier brut : `python data/telecharger.py`, puis exécuter le notebook.

## 5. Lancement

```bash
ollama serve                        # dans un premier terminal
python -m streamlit run app.py      # dans un second terminal
```

Tester le serveur seul dans l'inspecteur MCP : `mcp dev mcp_co2_server.py` (nécessite Node.js).

## 6. Exemples de questions testées

Les chiffres ci-dessous sont ceux renvoyés par les tools ; la formulation exacte de la réponse varie d'une exécution à l'autre.

| Question | Tools appelés | Réponse (chiffres des tools) |
|---|---|---|
| Quels sont les 5 pays qui émettent le plus de CO2 en 2024 ? | `top_emetteurs` | Chine 12 401 Mt, États-Unis 4 912 Mt, Inde 3 176 Mt, Russie 1 788 Mt, Japon 970 Mt |
| Compare la France et l'Allemagne en 2024, puis d'où viennent les émissions de l'Allemagne ? | `comparer_pays`, `sources_emissions` | France 261 Mt (3,9 t/hab), Allemagne 574 Mt (6,8 t/hab) ; détail par source pour l'Allemagne |
| Et en 1990 ? (suivi) | `comparer_pays` | Même comparaison pour 1990 (France 396 Mt), grâce à la mémoire de la conversation |
| Fais-moi un graphique de l'évolution des émissions de la Chine depuis 1990 | `evolution_pays`, `make_dashboard` | Dashboard enregistré et affiché à droite dans l'application |

## 7. Limites connues

- Les noms de pays sont en anglais dans les données : l'agent doit traduire, et `chercher_pays` sert de filet de sécurité.
- 2025 est une estimation préliminaire du Global Carbon Project.
- Émissions territoriales et non de consommation : le CO2 des produits importés n'est pas compté.
- Pas de PIB ni d'autres gaz exposés : le system prompt demande à l'agent de le dire au lieu d'inventer, mais un modèle de 8 milliards de paramètres peut encore donner un chiffre « de mémoire » (cas documenté dans la section 9 du notebook).
- Le classement par habitant ignore les pays de moins d'un million d'habitants (sinon des micro-territoires arrivent en tête).
- La mémoire (`MemorySaver`) est en RAM : elle disparaît quand on relance l'application.
