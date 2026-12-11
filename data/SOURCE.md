# Source des données

| | |
|---|---|
| Jeu | CO2 and Greenhouse Gas Emissions, Our World in Data |
| URL d'origine | https://github.com/owid/co2-data |
| Fichier brut | https://raw.githubusercontent.com/owid/co2-data/master/owid-co2-data.csv |
| Date de récupération | 11 décembre 2026 |
| Licence | CC BY 4.0 (citer Our World in Data) |
| Sources amont | Global Carbon Project (CO2), Maddison Project / Banque mondiale (PIB), ONU (population) |
| Taille brute | 56 269 lignes x 79 colonnes, 1750 à 2025 |
| Taille nettoyée | 16 465 lignes x 13 colonnes, 1950 à 2025 |

Récupérer à nouveau le fichier brut : `python data/telecharger.py`.
Le fichier `co2_clean.csv` est produit par la section 4 du notebook `notebooks/01_exploration.ipynb`.

## Colonnes de `co2_clean.csv`

| Colonne | Description | Unité |
|---|---|---|
| country | Nom du pays ou de la région, en anglais | |
| year | Année | |
| iso_code | Code ISO 3166 à 3 lettres (vide pour les régions et le Kosovo) | |
| population | Population | habitants |
| gdp | PIB en dollars internationaux constants (souvent manquant après 2022) | $ PPA 2011 |
| co2 | Émissions territoriales de CO2 fossile et ciment | millions de tonnes (Mt) |
| co2_per_capita | CO2 par habitant | tonnes |
| share_global_co2 | Part du total mondial | % |
| coal_co2 | CO2 issu du charbon | Mt |
| oil_co2 | CO2 issu du pétrole | Mt |
| gas_co2 | CO2 issu du gaz | Mt |
| cement_co2 | CO2 issu de la production de ciment | Mt |
| type | `pays` ou `region` (World, continents, UE 27), ajoutée au nettoyage | |

## Limites
- 2025 est une estimation préliminaire du Global Carbon Project.
- Émissions territoriales (pas de consommation) : les importations ne sont pas comptées.
- Beaucoup de valeurs manquantes pour le gaz, le charbon et le PIB (non remplies volontairement).
- Valeurs par habitant aberrantes pour certains micro-territoires (ex. Sint Maarten dans les années 1950).
