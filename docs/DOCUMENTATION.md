# Génération procédurale de terrain : règles constructives contre IA par recherche

**Auteurs :** Ilias Reguig, El Mesbahy Yassine. 
**Module :** IAS Generative AI, projet « Génération de niveaux de plateforme » (A.-G. Bosser). 
**Dépôt :** celui-ci (le README donne les consignes d'exécution).

## 1. Comment nous avons implémenté les exigences

Le sujet demande : (2.1) un générateur constructif écrit à la main, puis une méthode d'IA, soit (2.2) Wave Function Collapse, soit (2.3) la recherche locale / métaheuristique ; et quelques niveaux générés que nous aimons, avec les raisons. 

Nous avons choisi un **jeu 3D et non le jeu de plateforme 2D du sujet** : un niveau est une grille 64 × 64 de hauteurs entières (0 à 40), dessinée dans Godot en colonnes de blocs, comme dans les jeux de type Minecraft. Classe selon la hauteur : eau ≤ 12, montagne ≥ 28, terre entre les deux.

- **2.1 Base constructive** (`algorithms/constructive.py`, portée dans `constructive.gd`). La grille est remplie case par case à partir des cases de gauche et du dessus déjà placées : les voisines diffèrent d'au plus 1 en plaine et 2 en montagne ; une case suit la moyenne de ses voisines avec une petite dérive ; quelques pics planifiés donnent une hauteur-guide vers laquelle montent les montagnes ; puis un léger flou et la suppression des pics isolés d'une case et des montagnes orphelines. Ni fonction de bruit, ni recherche.
- **2.3 Génération par recherche** (`algorithms/search.py`). Un terrain entier est un point de l'espace de recherche ; une **fonction de fitness** le note de 0 à 1 :
  `fitness = 0.3 mélange + 0.4 lissage + 0.15 isolées + 0.15 départ`
    - *mélange* (`proportions`) : proximité des parts eau / terre / montagne avec notre cible 30 / 55 / 15 %
    - *lissage* (`smooth`) : 1 / (1 + saut de hauteur moyen entre voisines + 10 × part de falaises de plus de 2)
    - *cellules isolées* (`isolated`) : pénalité pour les cases dont la classe ne correspond à aucune de leurs 4 voisines
    - *zone de départ* (`spawn`) : le bloc central de 8 × 8 doit être de la terre plane
- **Termes doux et mouvements.** Les termes sont **doux** (jamais « 0 si la règle est violée »), donc il existe toujours une direction d'amélioration. **Mouvements** communs aux deux algorithmes : modifier une case, la remplacer par la moyenne de ses voisines, flouter un carré, soulever ou creuser une colline ronde.
- **Escalade (hill climbing) :** proposer un mouvement, le garder sauf si le score baisse.
- **Algorithme génétique :** population de 10 ; sélection par tournoi (meilleur de 3) ; le croisement colle un rectangle aléatoire du parent B dans le parent A (copié ou moyenné) ; 4 à 10 mouvements aléatoires en mutation ; la survie garde les 10 meilleurs parmi parents et enfants.
- **2.2 Wave Function Collapse** (`algorithms/wfc.py`, portée dans `wfc.gd`). Idée : au lieu de noter des terrains complets, on construit le terrain case par case en respectant des règles de voisinage. Il y a 8 **tuiles** (eau profonde, eau, rivage, plaine, prairie, colline, montagne, pic), chacune avec une hauteur de base et un poids. **Règle :** deux cases voisines portent la même tuile ou des tuiles de niveaux consécutifs (l'eau profonde touche l'eau, jamais une montagne). Au départ, chaque case peut être n'importe quelle tuile (la « superposition »). On répète jusqu'à ce que toutes les cases soient décidées :
    - *observer* : choisir une case non décidée qui a le moins de tuiles possibles (entropie la plus basse) ;
    - *effondrer* : tirer sa tuile au hasard selon les poids, avec un bonus ×10 par voisine déjà décidée qui porte la même tuile (pour former de grandes zones plutôt que du bruit) et un rééquilibrage vers la part voulue de chaque tuile ;
    - *propager* : retirer chez les voisines, puis chez leurs voisines, toutes les tuiles devenues impossibles ; si une case n'a plus aucune tuile (contradiction), on recommence.

  Les tuiles deviennent des hauteurs, puis 5 passes de flou, la suppression des pics et creux d'une case, et la règle de pente maximale (2) adoucissent les bords. WFC ne cherche pas à améliorer un score : une seule passe, **pas de fonction de fitness**. Nous l'évaluons avec la même fitness que les autres, pour comparer.

**Protocole (comparaison équitable).** Pour chacune des 10 graines, les deux algorithmes partent des mêmes 30 grilles de bruit aléatoire (l'escalade de la meilleure, l'algorithme génétique des 10 meilleures), disposent des mêmes 200 000 évaluations de la fitness, et la base constructive est notée avec la même fonction. WFC ne reçoit pas de budget d'évaluations : il génère un terrain en une passe, puis on le note avec la même fonction.

## 2. Résultats (10 graines)

| | Fitness | mélange | lissage | isolées | départ | Bat la base |
|---|---|---|---|---|---|---|
| Base constructive | 0,730 ± 0,031 | 0,71 | 0,69 | 1,00 | 0,61 | sans objet |
| Escalade | **0,886 ± 0,011** | 1,00 | 0,73 | 1,00 | 0,96 | 10 / 10 |
| Algorithme génétique | 0,870 ± 0,011 | 1,00 | 0,69 | 1,00 | 0,96 | 10 / 10 |
| Génétique sans croisement (témoin) | 0,872 ± 0,011 | 1,00 | 0,70 | 1,00 | 0,96 | 10 / 10 |
| Wave Function Collapse | 0,739 ± 0,042 | 0,84 | 0,63 | 1,00 | 0,56 | 5 / 10 |

<img src="figures/maps.png" style="width:100%"><br>
<img src="figures/curves.png" style="width:52%"> <span style="display:inline-block;width:46%;vertical-align:top;font-size:7.8pt">En haut, de gauche à droite : la meilleure des 30 grilles aléatoires de départ, l'escalade, l'algorithme génétique, la base constructive et Wave Function Collapse, graine 10, vues de dessus (bleu : eau, sable et vert : terre, gris et blanc : montagne). En bas : fitness en fonction des évaluations, moyenne des 10 graines avec une bande d'un écart type ; la ligne pointillée est la base et la ligne mixte rouge est WFC, qui n'a pas de courbe puisqu'il génère en une passe.</span>

- Les deux recherches transforment du bruit aléatoire (fitness 0,30) en terrain cohérent et dépassent la base après 3 à 8 % du budget (l'algorithme génétique plus tôt que l'escalade : environ 8 000 contre 16 000 évaluations).
- **WFC fait à peu près comme la base constructive** (0,739 contre 0,730 ; il la bat sur 5 graines sur 10), loin des recherches. C'est attendu : il respecte les règles de voisinage mais ne vise ni la cible 30 / 55 / 15 (mélange 0,84) ni la zone de départ plate (0,56), car la fitness ne le guide pas. Son intérêt est ailleurs : des zones cohérentes obtenues sans fonction de score, et des règles faciles à modifier.
- **Le croisement n'aide pas ici :** en appariant les 10 graines, génétique moins sans croisement vaut −0,002 (5 victoires sur 10, t = −0,36). L'escalade bat l'algorithme génétique de 0,016 (8 victoires sur 10).

## 3. Ajouts, adaptations, variantes

- Visualiseur Godot : choix de l'algorithme, parcours ou lecture des 41 images d'une exécution, termes de fitness en direct, courbe de convergence avec dispersion, caméra en orbite, visite scriptée pour la démonstration.
- Protocole multi-graines et témoin sans croisement ; l'expérience est déterministe et parallèle (environ 10 minutes pour 30 exécutions).
- Étapes antérieures enlevées du dépôt : un script de bruit de Perlin (abandonné comme c'était pas l'objet du sujet) et le prototype d'automates cellulaires (carte de chaleur).

## 4. Ce que nous ferions avec plus de temps

- **Régler l'algorithme génétique** (taille de population, taille des mutations, forme du croisement) par un balayage sur quelques graines ; notre premier balayage rapide l'a déjà fait passer de 0,75 à 0,86 à 60 000 évaluations.
- **Jouabilité comme terme de fitness :** lancer un A* depuis le départ et noter la terre atteignable.
- **Diversité :** mesurer à quel point les terrains finaux diffèrent d'une graine à l'autre.

## 5. Déclaration d'usage d'un assistant IA

Un assistant a écrit la partie GDScript dans Godot, à partir de nos consignes et sous notre relecture. 
La partie python et algos de recherche et les décisions (abandonner Perlin, utiliser la recherche, grille de hauteurs 3D, quels algorithmes comparer...) sont les nôtres, et nous avons exécuté, relu et pouvons expliquer le code. 
