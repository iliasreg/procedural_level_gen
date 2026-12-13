# Contribution : Yassine (GitHub `Yassuiine`)

Nom et prénom : Yassine _<nom de famille à compléter>_. Binôme : Ilias Reguig (`iliasreg`).

Ma part : le **lissage du générateur constructif** et le **générateur Wave Function Collapse
(WFC)** avec son intégration à la comparaison. Ilias a écrit la première version du constructif,
le visualiseur Godot, les algorithmes de recherche et la fonction de fitness (que j'utilise pour
noter le WFC).

## 1. Générateur constructif : règles de lissage

La première version d'Ilias donnait un terrain irrégulier, avec des pics isolés et des
transitions brutales entre le sol et les montagnes. J'ai ajouté les règles ci-dessous
(commits `47729c6` et `4512cb4`, dans `algorithms/constructive.py` et `constructive.gd`).

**Sol**

| Règle | Avant | Après |
|---|---|---|
| Dérive aléatoire de la hauteur | -1, 0 ou +1 à chances égales | 0 dans 80 % des cas (`FLAT_P`) |
| Copie d'une voisine | non | 60 % des cellules copient leur voisine de gauche ou du dessus (`COPY_P`) |
| Écart maximal entre voisines | `max_step` (2) partout | 1 sous la hauteur 22 (`LAND_STEP`), `max_step` au-dessus |
| Hauteur visée | moyenne des voisines de gauche et du dessus | prolonge la pente (plan passant par gauche, haut et diagonale) |
| Flou | non | 2 passes (`SMOOTH_PASSES`) |
| Pics et creux d'une cellule | gardés | supprimés |

**Montagnes**

| Règle | Avant | Après |
|---|---|---|
| Sommets | aucun : les montagnes naissent de la dérive aléatoire | 2 sommets planifiés, loin l'un de l'autre et du bord (`PEAK_MIN` 34) |
| Montée vers un sommet | limitée seulement par `max_step` : transition brutale | cône guide autour du sommet, 1,5 bloc de moins par cellule d'éloignement (`PEAK_SLOPE`) ; les cellules sont tirées vers lui (`GUIDE_K`) |
| Montagne sans sommet | gardée | abaissée si aucun sommet à moins de 4 cellules (`PEAK_RADIUS`) |

Résultat, moyenne sur les graines 1 à 100 (fitness du projet) :

| Version | fitness | pente moyenne | pics isolés par carte |
|---|---|---|---|
| Première version | 0,635 | 0,92 | 396 |
| Version actuelle | 0,717 | 0,45 | 0,2 |

## 2. Wave Function Collapse (`algorithms/wfc.py`, `wfc.gd`)

### L'algorithme

```
chaque cellule commence avec les 8 tuiles possibles
répéter jusqu'à ce que chaque cellule ait une seule tuile :
    OBSERVER    prendre la cellule non décidée avec le moins de tuiles possibles
    EFFONDRER   choisir au hasard une de ses tuiles, selon les poids
    PROPAGER    retirer chez ses voisines les tuiles que la règle d'adjacence n'autorise plus
                (si une cellule n'a plus de tuile : contradiction, on recommence)
```

### Adaptation au terrain

- **Tuiles :** huit niveaux de terrain, chacun avec une hauteur de base et un poids. Le poids
  fixe la part de la carte que la tuile doit occuper.

  | tuile | deep | water | shore | plain | meadow | hill | mountain | peak |
  |---|---|---|---|---|---|---|---|---|
  | hauteur de base | 4 | 8 | 13 | 15 | 17 | 21 | 28 | 35 |
  | poids | 1,0 | 2,0 | 2,0 | 4,0 | 3,0 | 2,0 | 1,5 | 0,8 |

- **Règle d'adjacence :** deux voisines portent la même tuile ou des tuiles consécutives
  (deep à côté de water, water à côté de shore, ... mountain à côté de peak). Le terrain monte
  donc par paliers : une montagne ne touche jamais la mer.
- **Règle d'entropie :** l'entropie d'une cellule est le nombre de tuiles encore possibles ; on
  effondre en premier la cellule qui en a le moins (au hasard en cas d'égalité).
- **Deux ajouts au choix de la tuile :**
  - *Bonus de même tuile* : le poids d'une tuile est multiplié par `SAME_BONUS` (10) pour chaque
    voisine déjà décidée qui la porte. Cela crée de grandes régions au lieu de bruit.
  - *Facteur d'équilibre* : une tuile déjà au-dessus de sa part cible devient plus rare, une
    tuile en dessous devient plus courante. Cela garde de l'eau, de la terre et des montagnes.
- **Des tuiles aux hauteurs :** le WFC produit des tuiles, pas des hauteurs, et deux tuiles
  voisines peuvent différer de plusieurs blocs. On convertit donc chaque tuile en sa hauteur de
  base, puis on adoucit : flou (`SMOOTH_PASSES` = 5), suppression des pics isolés, et règle de
  pente (aucune cellule à plus de `max_step` au-dessus de sa voisine la plus basse).
- **Eau :** les cellules au niveau de la mer ou en dessous forment un fond rocheux sous une
  surface d'eau plate, ce qui garde la profondeur de la mer.

### Paramètres

| Paramètre | Valeur | Rôle | Si on baisse | Si on monte |
|---|---|---|---|---|
| `SAME_BONUS` | 10 | taille des régions | régions minuscules, terrain bruité | régions énormes, un seul type de terrain domine |
| poids des tuiles | tableau ci-dessus | part de chaque terrain | moins de ce terrain | plus de ce terrain |
| facteur d'équilibre | actif | garde les parts voulues | (désactivé) un terrain envahit la carte | - |
| `SMOOTH_PASSES` | 5 | douceur des bords | bords en marches d'escalier | relief très doux |
| `max_step` | 2 | pente maximale | 1 : terrain doux, presque sans montagnes | 3 : falaises de 3 blocs |

Ces effets sont mesurés dans l'étude d'ablation (`WFC_ABLATION_STUDY.md`).

### Intégration

- **Notation :** le WFC est noté avec la fitness d'Ilias sur les mêmes 10 graines : 0,739 en
  moyenne, contre 0,730 pour le constructif et 0,886 pour la meilleure recherche. Il est le
  plus faible sur la douceur et sur la zone d'apparition plate.
- **Visualiseur :** touche `5` pour le WFC, statistiques et ligne de référence sur le
  graphique, et le bouton lecture rejoue l'effondrement.

## 3. Avec plus de temps

- Tenir compte de la fitness dans le WFC (rejeter les cartes sous un seuil).
- Forcer une zone d'apparition plate au centre avant l'exécution.
- Utiliser une carte WFC comme point de départ de la recherche par escalade de colline.
