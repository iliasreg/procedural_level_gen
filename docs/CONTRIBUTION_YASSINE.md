# Contribution : Yassine (GitHub `Yassuiine`)

Nom et prénom : Yassine _<nom de famille à compléter>_. Binôme : Ilias Reguig (`iliasreg`).
Projet : terrain 3D en blocs généré de façon procédurale sous Godot 4, comparaison de
générateurs (constructif, par recherche, Wave Function Collapse).

Ma part : les **règles de lissage du générateur constructif**, et tout le **générateur Wave
Function Collapse** avec son intégration à la comparaison. Ilias a écrit la première version du
générateur constructif, le visualiseur Godot, et les algorithmes de recherche (escalade de
colline, génétique) avec la fonction de fitness ; j'utilise sa fitness pour noter le WFC.

**Assistance par IA (exigée par le cours) :** j'ai utilisé Claude Code (un assistant de
programmation par IA) pour construire le générateur WFC et son intégration au visualiseur, et
pour rédiger ce document. Je dois pouvoir expliquer chaque ligne lors de la soutenance ;
l'algorithme est expliqué ci-dessous.

## 1. Générateur constructif : règles pour un terrain plus lisse

La première version d'Ilias remplissait la grille cellule par cellule avec une dérive aléatoire
de -1, 0 ou +1. Elle donnait un sol irrégulier, des centaines de pics d'une seule cellule et
presque pas de montagnes. J'ai ajouté les règles ci-dessous (commits `47729c6`, `4512cb4` ;
Python dans `algorithms/constructive.py`, même logique dans `constructive.gd`).

**Sol**

| Règle | Valeur | Effet |
|---|---|---|
| Dérive calme : le changement aléatoire vaut 0 avec cette probabilité, sinon -1/+1 | `FLAT_P` 0,8 | longues étendues plates au lieu d'un tremblement constant |
| Copie d'une voisine : la cellule copie sa voisine de gauche ou du dessus avec cette probabilité | `COPY_P` 0,6 | plaques plates |
| Petit pas en basse altitude : les voisines diffèrent d'au plus 1 sous la hauteur 22 | `LAND_STEP` 1, `HIGH` 22 | plaines douces, pas plus grands réservés aux montagnes |
| Prédiction par plan : prolonger la pente à partir des cellules gauche, haut et diagonale | - | les pentes continuent au lieu de zigzaguer |
| Flou léger, 2 passes, noyau (2 x soi + 4 voisines) / 6 | `SMOOTH_PASSES` 2 | retire la rugosité restante ; conserve la règle de pente |
| Suppression des pics et creux : une cellule au-dessus (en dessous) de ses 4 voisines prend la valeur de la plus haute (basse) | 2 passes | plus de tours ni de trous d'une cellule |

**Montagnes**

| Règle | Valeur | Effet |
|---|---|---|
| Planifier quelques sommets (2 par défaut), éloignés entre eux et du bord | `PEAK_MIN` 34 | les montagnes ont une raison d'être |
| Hauteur guide : un cône autour de chaque sommet, qui baisse de 1,5 bloc par cellule de distance ; les cellules au-dessus de la hauteur 22 sont tirées vers lui | `PEAK_SLOPE` 1,5, `GUIDE_K` 0,5 | une vraie pente jusqu'à chaque sommet |
| Montagnes orphelines : une région de montagne (hauteur >= 28) sans sommet planifié à moins de 4 cellules est abaissée à 27 | `PEAK_RADIUS` 4 | plus de bosses au hasard |

Mesuré sur les graines 1 à 100 (64 x 64, `max_step` 2, fitness du projet de `search.py`) :

| Version | fitness | terme douceur | pente moy. entre voisines | pics par carte | part de montagne |
|---|---|---|---|---|---|
| Première version d'Ilias | 0,635 | 0,522 | 0,92 | 395,7 | 2 % |
| + règles du sol et des montagnes (`47729c6`) | 0,691 | 0,636 | 0,57 | 1,0 | 13 % |
| + flou et dérive plus calme (`4512cb4`, actuelle) | 0,717 | 0,691 | 0,45 | 0,2 | 13 % |

## 2. Wave Function Collapse (`algorithms/wfc.py`, `wfc.gd`)

### L'algorithme

```
chaque cellule commence avec les 8 tuiles possibles
répéter jusqu'à ce que chaque cellule ait une seule tuile :
    OBSERVER    prendre une cellule non décidée avec le moins de tuiles possibles
    EFFONDRER   choisir au hasard une de ses tuiles, selon les poids
    PROPAGER    retirer chez ses voisines les tuiles que la règle d'adjacence n'autorise plus ;
                continuer de proche en proche tant que quelque chose change ;
                une cellule sans aucune tuile est une contradiction : on recommence
```

### Comment il a été adapté au terrain

- **Les tuiles sont des niveaux de hauteur, pas des images.** Huit tuiles, du plus bas au plus haut :

  | tuile | deep | water | shore | plain | meadow | hill | mountain | peak |
  |---|---|---|---|---|---|---|---|---|
  | hauteur de base | 4 | 8 | 13 | 15 | 17 | 21 | 28 | 35 |
  | poids | 1,0 | 2,0 | 2,0 | 4,0 | 3,0 | 2,0 | 1,5 | 0,8 |

  Les poids fixent la part de la carte que chaque tuile doit prendre. Les niveaux de terre
  (shore à hill) ne sont écartés que de 2 blocs pour que la terre reste douce.
- **Règle d'adjacence (`COMPAT`) :** deux voisines doivent porter la **même tuile ou des
  tuiles à un niveau d'écart** (deep à côté de water, water à côté de shore ... mountain à côté
  de peak). Cela force chaque frontière à monter par paliers : aucune montagne ne peut toucher
  la mer.
- **Règle d'entropie :** l'entropie d'une cellule est le **nombre de tuiles encore possibles**
  (2 à 8). La cellule qui en a le moins est effondrée en premier, avec un choix aléatoire en
  cas d'égalité. Elles sont rangées en seaux par nombre de tuiles, donc chaque étape est peu
  coûteuse. Une cellule qui n'a plus qu'une tuile est déjà décidée par la propagation.
- **Choix pondéré, avec deux ajouts au WFC simple :**
  - *Bonus de même tuile :* le poids d'une tuile est multiplié par `SAME_BONUS` (10) pour
    chaque voisine décidée qui la porte déjà. Cela fait grandir de grandes régions au lieu de
    bruit.
  - *Facteur d'équilibre :* le poids est aussi multiplié par
    `(part x cellules_faites + 1) / (fois_utilisée + 1)` : une tuile déjà au-dessus de sa part
    cible devient plus rare, une tuile en dessous devient plus courante. Cela empêche un type
    de terrain de prendre toute la carte et garde de l'eau, de la terre et des montagnes.
- **Des tuiles au terrain :**
  1. hauteur de base par tuile ;
  2. `SMOOTH_PASSES` (5) passes de flou avec le noyau du constructif (2 x soi + 4 voisines) / 6 ;
  3. suppression des pics et creux (2 passes) ;
  4. **règle de pente** : abaisser toute cellule située à plus de `max_step` au-dessus de sa
     voisine la plus basse, jusqu'à ce que plus rien ne change (les hauteurs ne font que
     baisser, donc cela se termine toujours). Ensuite deux voisines ne diffèrent jamais de
     plus de `max_step`.
- **Eau :** toute cellule au niveau de la mer (12) ou en dessous est un fond rocheux ; le
  visualiseur dessine une seule surface d'eau plate et transparente au-dessus, de sorte que la
  mer garde sa profondeur mais paraît plate.
- **Contradictions :** avec cette règle d'adjacence, aucune n'est survenue sur 2700 exécutions
  de test ; la boucle de redémarrage est conservée par sécurité.

### Ce que contrôle chaque paramètre

Les valeurs ci-dessous sont des moyennes sur 100 graines issues de l'étude d'ablation (voir
`WFC_ABLATION_STUDY.md`). Référence = les valeurs du code. La « fitness » est le score d'Ilias
(0 à 1).

| Paramètre | Référence | Ce qu'il fait | Plus bas / désactivé | Plus haut |
|---|---|---|---|---|
| `SAME_BONUS` | 10 | à quel point une tuile copie ses voisines | 1 (désactivé) : fitness 0,677, régions de 3 cellules (bruit), 2 % de montagne ; 3 : 0,694, 9 cellules | 30 : 0,647, régions de 35 cellules mais 27 % de montagne ; 100 : 0,584, 46 % d'eau, 17 % de terre |
| poids des tuiles | tableau ci-dessus | part de chaque type de terrain | tous égaux : fitness 0,538, 48 % d'eau, 8 % de terre, 44 % de montagne | attendu (non mesuré un par un) : plus de poids sur `plain` / `meadow` donne plus de terre, sur `water` plus de mer, sur `mountain` / `peak` plus de montagnes |
| facteur d'équilibre | actif | garde les parts des tuiles proches des poids | désactivé : fitness 0,643, seulement 5,5 tuiles sur 8 utilisées, grandes variations d'une carte à l'autre | - |
| `SMOOTH_PASSES` | 5 | douceur des frontières | 0 : pente moy. 0,85, 25 pics par carte ; 2 : 0,74 | 10 : pente moy. 0,51, fitness 0,742, relief conservé (5,9) |
| `max_step` | 2 | pente maximale autorisée entre voisines | 1 : le plus doux (fitness 0,729) mais seulement 2 % de montagne | 3 : 0,691, des sauts de 3 apparaissent (2 % des bords) |
| portée de l'adjacence | 1 niveau | raideur du terrain brut | 0 : une seule tuile pour toute la carte | 2 niveaux : pente brute moy. 2,1 et 11 pics ; aucune règle : 4,4 |
| suppression des pics | active | cosmétique : tours et trous isolés | désactivée : 9,8 pics par carte au lieu de 2,5, même fitness | - |
| règle de `max_step` | active | la garantie de pente | désactivée : sauts de 4 et plus, 2 % de falaises | - |

Pour régler à son goût : pour une carte plus **sauvage**, augmenter les poids de `hill`,
`mountain`, `peak`, baisser `SMOOTH_PASSES`, utiliser `max_step` 3. Pour une carte plus
**calme**, augmenter `plain` / `meadow`, utiliser `max_step` 1 et 8 à 10 passes de flou. Pour
des **biomes plus grands**, monter `SAME_BONUS` à 10 à 20 ; à partir de 30 le mélange se
dégrade.

### Intégration au projet

- **Notation :** le WFC est noté avec la fitness d'Ilias sur les mêmes 10 graines
  (`search.py --add-wfc`) : moyenne 0,739, contre 0,730 pour le constructif, 0,886 pour
  l'escalade de colline, 0,870 pour l'algorithme génétique. Il bat le constructif sur 5
  graines sur 10, et il est le plus faible en douceur (0,63) et sur la zone d'apparition plate
  (0,56).
- **Visualiseur :** le WFC se choisit avec la touche `5` (port Godot avec `9`), avec son
  panneau de statistiques et une ligne de référence en pointillés sur le graphique ; le
  **bouton lecture rejoue l'effondrement** : 40 images où chaque cellule non décidée affiche la
  hauteur moyenne de ses tuiles restantes, d'une moyenne floue jusqu'au terrain final. Les
  touches numériques utilisent les codes de touches physiques et fonctionnent donc sur les
  claviers AZERTY.
- **Port Godot :** `wfc.gd` est une version GDScript du même générateur (sans le rejeu).

## 3. Ce que je ferais avec plus de temps

- Faire tenir compte de la fitness au WFC (par exemple rejeter les cartes sous un seuil, ou
  repondérer les tuiles à partir du score) : le générateur ignore pour l'instant les termes de
  fitness où il est le plus faible (zone d'apparition, douceur).
- Ajouter une contrainte d'apparition : forcer le bloc central 8 x 8 en tuiles plain avant
  l'exécution.
- Hybride : utiliser une carte WFC comme point de départ de la recherche par escalade de colline.
- Tester davantage les changements du visualiseur Godot (rejeu, touches) : l'assistant IA n'a
  pas pu exécuter Godot dans son environnement, ils n'ont donc été vérifiés qu'en lançant le
  projet à la main.
