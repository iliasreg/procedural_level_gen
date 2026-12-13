# procedural_level_gen

**Auteurs :** Ilias Reguig, Yassine El Mesbahy.
Projet IAS « Génération procédurale de niveaux », adapté à un terrain 3D en blocs (une grille de
hauteurs 64 x 64) sous Godot 4. Nous comparons trois familles de générateurs avec la même
fonction de score.

> BROUILLON. Les passages entre crochets sont à compléter ou à valider par les deux auteurs.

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
- Recuit simulé et terme de jouabilité dans la fonction de fitness [Ilias].
- WFC guidé par la fitness (rejeter les cartes faibles) et zone d'apparition plate imposée.

## Éthique et impact [résumé ; à valider avec Ilias]

- Pas d'entraînement, pas de jeu de données, pas de GPU : petit calcul sur processeur ; nous
  n'avons pas mesuré l'énergie et ne donnons aucun chiffre.
- La fonction de fitness est notre propre idée d'un bon niveau : le générateur optimise ce que
  nous avons écrit. Un score peut être trompé (une carte plate d'une seule tuile obtient la
  meilleure fitness de notre étude) : il faut regarder le résultat, pas seulement le nombre.
- La recherche bat le constructif sur notre propre score, ce qui ne prouve rien de plus général.
- La génération procédurale déplace le travail du level design vers l'écriture d'objectifs et le
  jugement des résultats.

## Déclaration d'usage de l'IA

Nous avons utilisé un assistant de programmation par IA (Claude Code). Les idées, les
algorithmes et les règles (constructif, recherche, fonction de fitness, WFC) viennent de nous ;
le code correspondant a été écrit par l'assistant à partir de nos instructions et de nos
retours. L'assistant a aussi écrit le code du visualiseur Godot (`world.gd`, scène, graphiques,
rejeu) et la documentation. Nous pouvons expliquer chaque fonction.

## Configuration

Python 3, numpy, scipy, matplotlib ; Godot 4.x (projet enregistré avec 4.7). Aucune autre
bibliothèque, aucun jeu de données, aucun GPU.
