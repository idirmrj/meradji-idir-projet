"""Télécharge le fichier brut de Our World in Data (CO2 par pays).

Lancement avec python data/telecharger.py
Le nettoyage se fait dans notebooks/01_exploration.ipynb qui produit data/co2_clean.csv
"""
import os

import requests

URL = "https://raw.githubusercontent.com/owid/co2-data/master/owid-co2-data.csv"
SORTIE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "owid-co2-data.csv")

if __name__ == "__main__":
    # téléchargement puis écriture du fichier à côté de ce script
    reponse = requests.get(URL, timeout=60)
    reponse.raise_for_status()
    with open(SORTIE, "wb") as f:
        f.write(reponse.content)
    print(f"OK {SORTIE} ({len(reponse.content) / 1e6:.1f} Mo)")
