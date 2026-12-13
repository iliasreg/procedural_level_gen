# Note personnelle : Ilias Reguig


## 1. Ce que j'ai fait (d'après l'historique git)

| Date | Commit | Contenu |
|---|---|---|
| 16 nov. | Initial commit | dépôt |
| 23 nov. | Perlin noise script | une première approche classique ; abandonnée quand notre tutrice a dit que le bruit n'est pas l'objet du sujet |
| 30 nov. | Constructive terrain baseline | grille de hauteurs par règles (`algorithms/constructive.py`) |
| 30 nov. | Godot viewer | première version du visualiseur 3D (`world.gd`, `constructive.gd`) |
| 7 déc. | Search-based terrain generation and viewer | fonction de fitness, escalade, algorithme génétique, choix de l'algorithme dans Godot |
| 11 déc. | Search improvements over 10 seeds | même départ pour les deux algorithmes, nouveaux mouvements de lissage, témoin sans croisement, courbe avec dispersion, visite de démonstration |
| 12 déc. | Documentation | README, document de projet, étude éthique et écologique, cette note |

Les commits de Yassine (prototype d'automates cellulaires, README et générateur constructif plus lisse avec pics) sont visibles dans le même historique.

## 2. Les décisions que j'ai prises

- Abandonner le bruit de Perlin et passer à une méthode d'IA par recherche, après le retour de M. BOSSER.
- Choisir un terrain 3D en blocs (une grille de hauteurs) au lieu du jeu de plateforme 2D du sujet.
- Demander que l'algorithme génétique et l'escalade soient comparés dans Godot, avec un moyen de choisir l'algorithme.
- Repérer que la première comparaison faisait partir les deux algorithmes de grilles aléatoires différentes.
- Demander des résultats plus lisses ; cela a produit les mouvements de lissage et la pénalité des falaises.

## 3. Repères dans le code

- **Fonction de fitness :** `fitness_terms()` et `WEIGHTS` dans `algorithms/search.py`. Quatre termes doux dans [0, 1], somme pondérée. Les poids et la cible 30 / 55 / 15 sont notre choix.
- **Pourquoi des termes doux :** une règle du type « score 0 si violée » donne le même score à tous les voisins, et la recherche ne sait plus dans quel sens aller.
- **Escalade :** `hill_climb()`. Un mouvement aléatoire, évaluation, on le garde si le score n'est pas plus bas. Elle peut rester bloquée sur un maximum local.
- **Algorithme génétique :** `genetic()`. `tournament()` choisit les parents, `crossover()` colle un rectangle d'un parent dans l'autre, `random_move()` mute, les 10 meilleurs parmi parents et enfants survivent.
- **Comparaison équitable :** `start_population()` donne les mêmes grilles aux deux algorithmes ; les deux disposent de 200 000 évaluations (`Recorder`, `evals`) ; `run_one()` lance une exécution ; `main()` répète sur 10 graines et calcule moyenne et dispersion.
- **Base constructive :** `generate_with_peaks()` dans `algorithms/constructive.py` : remplissage case par case à partir des voisines de gauche et du dessus, pas limité, pics planifiés, puis flou et suppression des pointes.

## 4. Points ouverts

- Sur 10 graines : base 0,730, escalade 0,886, génétique 0,870, génétique sans croisement 0,872. Les deux recherches battent la base sur les 10 graines.
- **Le croisement n'a pas aidé.** Génétique contre sans croisement : −0,002, 5 victoires sur 10. La partie « génétique » n'est donc pas ce qui fait marcher l'algorithme ici.
- **La comparaison avec la base n'est pas neutre :** les recherches optimisent cette fonction de fitness et la base n'a jamais été réglée pour elle.
- La même expérience relancée a donné des nombres identiques (graines déterministes).

## 5. Retour sur le travail (points de départ, à reformuler)

- **Ce qui a bien marché :** la recherche a nettement transformé du bruit en terrain cohérent, et le test multi-graines a rendu les affirmations solides.
- **Ce qui s'est mal passé :** j'ai commencé par le bruit de Perlin, qui n'était pas l'objet du sujet ; la première comparaison des recherches n'était pas équitable ; l'algorithme génétique a d'abord obtenu un score très inférieur à l'escalade (0,51 contre 0,66) jusqu'à ce que les mouvements et les paramètres soient corrigés ; et le score récompensait d'abord des forêts de pointes laides.
- **Ce que j'ai appris :** le choix de l'objectif compte plus que le choix de l'algorithme ; un nombre n'est pas un résultat tant qu'on n'a pas regardé la sortie ; une comparaison équitable demande le même départ, le même budget et plusieurs graines.
- **Ce que je ferais ensuite :** étendre le monde du jeux et voir l'impact de combiner plusieurs algorithmes à la fois.

