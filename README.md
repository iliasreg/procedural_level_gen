# procedural_level_gen

**Auteurs :** Ilias Reguig, Yassine El Mesbahy.
Projet IAS « Génération procédurale de niveaux », adapté à un terrain 3D en blocs (une grille de
hauteurs 64 x 64) sous Godot 4. Nous comparons trois familles de générateurs avec la même
fonction de score.

## Lancer le projet

- **Visualiseur :** Godot 4.x. `Import` de `project.godot`, puis F5 (ou `godot4 --path .`).
  La scène principale `main.tscn` est déjà configurée.
- **Algorithmes (Python 3) :** `pip install -r algorithms/requirements.txt` (numpy, scipy,
  matplotlib), puis depuis `algorithms/` :
  - `python constructive.py` : générateur constructif ;
  - `python wfc.py` : Wave Function Collapse ;
  - `python search.py` : escalade et génétique sur 10 graines (écrit `data/search_results.json`) ;
  - `python wfc_study.py --seeds 100 --figures` : étude d'ablation du WFC (environ 2 minutes).
- Les résultats sont déterministes (graines fixes) : relancer donne les mêmes nombres.

**Touches du visualiseur :** `1` constructif, `2` escalade, `3` génétique, `4` génétique sans
croisement, `5` WFC, `0` / `9` ports Godot du constructif / du WFC, `←` `→` images de la
recherche, `P` lecture (pour le WFC : rejeu de l'effondrement), `C` caméra orbitale,
`WASD` / `Espace` / `Maj` vol libre, `Échap` libère la souris.

## Ce que nous avons implémenté

| Partie | Fichiers | Principe |
|---|---|---|
| Constructif (§2.1) | `algorithms/constructive.py`, `constructive.gd` | remplissage case par case par règles ; sommets planifiés avec cône guide ; flou, suppression des pics, montagnes sans sommet aplaties |
| Recherche (§2.3) | `algorithms/search.py` | fonction de fitness (4 termes doux), escalade, algorithme génétique avec et sans croisement ; même départ, même budget (200 000 évaluations), 10 graines |
| Wave Function Collapse | `algorithms/wfc.py`, `wfc.gd` | 8 tuiles de hauteur, adjacence « même tuile ou niveau voisin », entropie = nombre de tuiles possibles, bonus de même tuile, facteur d'équilibre, puis flou et règle de pente |
| Visualiseur | `world.gd`, `main.tscn` | terrain en colonnes, eau plate sur fond rocheux, panneau de statistiques, courbes moyenne ± écart-type |

**Résultats (fitness moyenne sur 10 graines) :** constructif 0,730 ; WFC 0,739 ; génétique 0,870 ;
génétique sans croisement 0,872 ; escalade 0,886. Les deux recherches battent le constructif sur
10 graines sur 10 ; le WFC sur 5 sur 10. Le croisement n'aide pas ici. La comparaison favorise
la recherche, qui optimise exactement ce score.

## Ajouts et variantes

- Passage du jeu de plateforme 2D du sujet à un terrain 3D en blocs.
- Fonction de fitness à termes doux (mélange eau/terre/montagne, douceur avec pénalité des
  falaises, cellules isolées, zone d'apparition plate).
- WFC adapté au terrain : tuiles = niveaux de hauteur, bonus de même tuile, facteur d'équilibre,
  post-traitement (flou, pics, règle de pente), fond rocheux sous une eau plate, rejeu animé.
- Étude d'ablation du WFC (25 variantes, 100 graines) : `docs/WFC_ABLATION_STUDY.md`.

## Avec plus de temps

- Génération infinie du terrain : générer de nouvelles zones en s'approchant des bords.
- Comparer les performances des algorithmes dans cette génération infinie.
- Faire apparaître des créatures avec ces algorithmes et comparer leur répartition.
- WFC guidé par la fitness (rejeter les cartes faibles) et zone d'apparition plate imposée.

## Éthique et environnement

Détail dans `docs/ETHICS_AND_ENVIRONMENT.md`.

- **Empreinte faible :** pas d'entraînement, pas de jeu de données, pas de GPU. La partie IA est une
  recherche qui note des terrains avec une fonction écrite à la main : c'est un petit calcul sur
  un ordinateur portable. Nous n'avons pas mesuré l'énergie, donc nous ne donnons pas de chiffre.
- **On peut calculer moins :** l'algorithme génétique atteint 0,849 à 30 000 évaluations contre
  0,870 à 200 000. S'arrêter là réduirait le calcul de 85 % pour environ 0,02 de fitness.
  La recherche ne vaut son coût que pour ce que les règles contrôlent mal (mélange eau / terre /
  montagne : 1,00 avec la recherche, 0,71 avec les règles).
- **Le goût est le nôtre :** la fitness (mélange 30 / 55 / 15, zone de départ plate, pentes
  douces) est notre idée d'un bon niveau ; le générateur ne fait que l'imiter. L'outil remplace
  une partie du placement des cases, pas le jugement de la personne qui écrit la fonction.
- **Données et droits :** nous n'entraînons rien, donc aucune œuvre n'est copiée. Toute donnée
  d'entrée future (exemple pour le WFC, graphismes) devra avoir une licence libre.

## Déclaration d'usage de l'IA

Nous avons utilisé un assistant IA pour la partie Godot. Les idées, les
algorithmes et les règles (constructif, recherche, fonction de fitness, WFC) viennent de nous ;
le code .gd correspondant a été écrit par l'assistant à partir de nos instructions et de nos
retours.

## Configuration

Python 3, numpy, scipy, matplotlib ; Godot 4.x (projet enregistré avec 4.7).
