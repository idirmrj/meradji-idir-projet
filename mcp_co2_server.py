"""Serveur MCP co2, expose les données CO2 de Our World in Data à l'agent.

Lancer seul pour tester    python mcp_co2_server.py
Inspecteur MCP             mcp dev mcp_co2_server.py
"""
import os

import duckdb
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("co2")

# chemin relatif au fichier comme ca ca marche peu importe d'ou on lance
CSV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "co2_clean.csv")

# on charge le csv une seule fois au démarrage dans une table duckdb en mémoire
# le chemin vient de notre code et pas du llm donc ok de le mettre direct dans la requête
con = duckdb.connect()
con.execute(f"CREATE TABLE co2 AS SELECT * FROM read_csv_auto('{CSV_PATH}')")

# un nom de colonne peut pas etre un paramètre sql donc liste blanche
INDICATEURS = ["co2", "co2_per_capita", "share_global_co2"]
UNITES = {"co2": "Mt", "co2_per_capita": "t/hab", "share_global_co2": "%"}


def requete(sql, params=None):
    # un curseur par appel au cas ou deux tools tournent en même temps
    # les ? sont remplacés par duckdb donc pas d'injection possible
    return con.cursor().execute(sql, params or []).fetchall()


def fmt(x, decimales=1):
    # n.d. si la valeur manque sinon nombre avec espaces pour les milliers
    if x is None:
        return "n.d."
    return f"{x:,.{decimales}f}".replace(",", " ")


@mcp.tool()
def chercher_pays(recherche: str) -> str:
    """Trouve le nom exact d'un pays ou d'une région dans les données.
    Les noms sont en anglais (France, Germany, United States, China, World).
    À appeler en premier si on n'est pas sûr de l'orthographe.

    Args:
        recherche: un morceau du nom en anglais
    """
    try:
        lignes = requete(
            "SELECT DISTINCT country, type FROM co2 WHERE country ILIKE ? ORDER BY country LIMIT 15",
            [f"%{recherche}%"],
        )
        if not lignes:
            return f"Aucun pays ne contient « {recherche} ». Les noms sont en anglais, essaie la traduction."
        return "Noms trouvés : " + ", ".join(f"{pays} ({t})" for pays, t in lignes)
    except Exception as e:
        return f"Erreur dans chercher_pays : {e}"


@mcp.tool()
def top_emetteurs(annee: int, n: int = 10, indicateur: str = "co2") -> str:
    """Classe les pays qui émettent le plus de CO2 une année donnée.

    Args:
        annee: année entre 1950 et 2025
        n: nombre de pays à renvoyer (1 à 20)
        indicateur: "co2" (total en Mt), "co2_per_capita" (t par habitant) ou "share_global_co2" (% du total mondial)
    """
    if indicateur not in INDICATEURS:
        return f"Indicateur inconnu : {indicateur}. Choix possibles : {', '.join(INDICATEURS)}."
    n = max(1, min(n, 20))

    # par habitant on vire les micro pays sinon le classement veut rien dire
    filtre_pop = "AND population >= 1000000" if indicateur == "co2_per_capita" else ""
    try:
        # indicateur vient de la liste blanche donc on peut le mettre dans la requête
        lignes = requete(
            f"""SELECT country, {indicateur} FROM co2
                WHERE type = 'pays' AND year = ? AND {indicateur} IS NOT NULL {filtre_pop}
                ORDER BY {indicateur} DESC LIMIT ?""",
            [annee, n],
        )
        if not lignes:
            return f"Pas de données pour l'année {annee} (les données vont de 1950 à 2025)."

        texte = f"Top {n} des pays en {annee} selon {indicateur} :\n"
        for rang, (pays, valeur) in enumerate(lignes, start=1):
            texte += f"{rang}. {pays} : {fmt(valeur, 2)} {UNITES[indicateur]}\n"
        return texte.strip()
    except Exception as e:
        return f"Erreur dans top_emetteurs : {e}"


@mcp.tool()
def evolution_pays(pays: str, debut: int = 1990, fin: int = 2025) -> str:
    """Donne l'évolution du CO2 d'un pays entre deux années (total en Mt et par habitant)
    avec la variation en % entre la première et la dernière année.

    Args:
        pays: nom exact en anglais, utiliser chercher_pays si besoin
        debut: première année (>= 1950)
        fin: dernière année (<= 2025)
    """
    try:
        lignes = requete(
            """SELECT year, co2, co2_per_capita FROM co2
               WHERE country = ? AND year BETWEEN ? AND ? ORDER BY year""",
            [pays, debut, fin],
        )
        if not lignes:
            return f"Aucune donnée pour « {pays} » entre {debut} et {fin}. Vérifie le nom avec chercher_pays."

        # si la période est longue on garde une année sur 5 plus la dernière sinon la réponse est trop longue
        if len(lignes) > 15:
            lignes = [l for l in lignes if l[0] % 5 == 0 or l == lignes[-1]]

        texte = f"Évolution du CO2 pour {pays} :\n"
        for annee, total, par_hab in lignes:
            texte += f"- {annee} : {fmt(total)} Mt, {fmt(par_hab, 2)} t/hab\n"

        # variation entre la première et la dernière année
        premier, dernier = lignes[0], lignes[-1]
        if premier[1] and dernier[1] is not None:
            variation = (dernier[1] - premier[1]) / premier[1] * 100
            texte += f"Variation {premier[0]} -> {dernier[0]} : {variation:+.1f} %"
        return texte.strip()
    except Exception as e:
        return f"Erreur dans evolution_pays : {e}"


@mcp.tool()
def sources_emissions(pays: str, annee: int) -> str:
    """Détaille d'où viennent les émissions d'un pays une année donnée
    (charbon, pétrole, gaz, ciment) en Mt et en % du total.

    Args:
        pays: nom exact en anglais
        annee: année entre 1950 et 2025
    """
    try:
        lignes = requete(
            "SELECT co2, coal_co2, oil_co2, gas_co2, cement_co2 FROM co2 WHERE country = ? AND year = ?",
            [pays, annee],
        )
        if not lignes:
            return f"Aucune donnée pour « {pays} » en {annee}. Vérifie le nom avec chercher_pays."

        total, charbon, pétrole, gaz, ciment = lignes[0]
        texte = f"Sources des émissions de {pays} en {annee} (total {fmt(total)} Mt) :\n"
        for nom, valeur in [("charbon", charbon), ("pétrole", pétrole), ("gaz", gaz), ("ciment", ciment)]:
            # part en % seulement si on a la valeur
            part = f"{valeur / total * 100:.0f} %" if valeur is not None and total else "n.d."
            texte += f"- {nom} : {fmt(valeur)} Mt ({part})\n"
        return texte.strip()
    except Exception as e:
        return f"Erreur dans sources_emissions : {e}"


@mcp.tool()
def comparer_pays(pays: list[str], annee: int) -> str:
    """Compare plusieurs pays ou régions la même année
    (CO2 total, par habitant, part du total mondial, population).

    Args:
        pays: liste de noms exacts en anglais (8 max)
        annee: année entre 1950 et 2025
    """
    if not pays:
        return "Donne au moins un pays."
    pays = pays[:8]
    try:
        # un ? par pays comme ca la liste reste paramétrée
        marques = ", ".join("?" for _ in pays)
        lignes = requete(
            f"""SELECT country, co2, co2_per_capita, share_global_co2, population FROM co2
                WHERE year = ? AND country IN ({marques}) ORDER BY co2 DESC""",
            [annee, *pays],
        )

        texte = f"Comparaison en {annee} :\n"
        for nom, total, par_hab, part, pop in lignes:
            pop_txt = "n.d." if pop is None else f"{pop / 1e6:.1f} M hab"
            texte += f"- {nom} : {fmt(total)} Mt, {fmt(par_hab, 2)} t/hab, {fmt(part, 2)} % du mondial, {pop_txt}\n"

        # on signale les noms pas trouvés pour que l'agent corrige
        absents = [p for p in pays if p not in {l[0] for l in lignes}]
        if absents:
            texte += f"Introuvables (vérifier avec chercher_pays) : {', '.join(absents)}"
        return texte.strip()
    except Exception as e:
        return f"Erreur dans comparer_pays : {e}"


if __name__ == "__main__":
    # transport stdio par défaut, c'est le client qui lance ce fichier
    mcp.run()
