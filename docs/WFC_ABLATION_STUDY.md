# Étude d'ablation de notre générateur de terrain Wave Function Collapse

Document séparé du document de contribution. Chaque chiffre ci-dessous provient d'une vraie
exécution de [`algorithms/wfc_study.py`](../algorithms/wfc_study.py) ; les résultats bruts sont
dans [`data/wfc_study.json`](../data/wfc_study.json).

```bash
cd algorithms
python wfc_study.py --seeds 100 --figures     # environ 100 s sur 8 cœurs
```

## 1. Objectif

Comprendre **pourquoi** notre générateur WFC produit le terrain qu'il produit. La méthode est
expérimentale : pour savoir ce que fait une partie d'un algorithme, on la retire, on la remplace
ou on la modifie, puis on regarde ce qui change. L'étude répond, mesures à l'appui, aux questions
suivantes :

1. Qu'apporte la **fonction d'entropie** (le choix de la prochaine cellule à effondrer) ?
2. Qu'apporte la **règle d'adjacence**, et quelle doit être sa sévérité ?
3. Qu'apportent nos propres **ajouts** au WFC simple (poids des tuiles, bonus de même tuile,
   facteur d'équilibre) ?
4. Qu'apporte chaque étape du **post-traitement** (flou, suppression des pics, règle de pente) ?
5. Que fait chaque **paramètre** sur une plage de valeurs ?

## 2. Le Wave Function Collapse en bref

Le WFC remplit une grille de tuiles de sorte que chaque paire de voisines soit autorisée par une
règle d'adjacence.

```
chaque cellule commence avec TOUTES les tuiles possibles
répéter jusqu'à ce que chaque cellule ait une seule tuile :
    1. OBSERVER   choisir la cellule non décidée d'entropie la plus basse (le moins d'options / les plus prévisibles)
    2. EFFONDRER  choisir au hasard (selon les poids) une de ses tuiles restantes
    3. PROPAGER   retirer chez les voisines toutes les tuiles que la règle d'adjacence interdit désormais,
                  et continuer de proche en proche tant que quelque chose change
                  si une cellule n'a plus aucune tuile : contradiction, on recommence
```

Trois idées portent l'algorithme : l'**entropie** décide de l'ordre, la **règle d'adjacence**
décide ce qui peut se toucher, et la **propagation** fait que chaque choix contraint les suivants.

## 3. Notre WFC modifié

Les tuiles sont huit niveaux de terrain (`deep, water, shore, plain, meadow, hill, mountain,
peak`) avec des hauteurs de base de 4, 8, 13, 15, 17, 21, 28, 35 et des poids de 1, 2, 2, 4, 3,
2, 1,5, 0,8 (les poids fixent la part voulue de chaque tuile). La grille fait 64 x 64. Ce qui
diffère de l'algorithme classique :

| Partie | WFC classique | Le nôtre (`wfc.py`) |
|---|---|---|
| Entropie | entropie de Shannon des poids des tuiles | **nombre de tuiles encore possibles** (choix aléatoire parmi les minimums, rangé en seaux) |
| Adjacence | table apprise à partir d'un exemple ou écrite pour chaque paire de tuiles | **même tuile ou un niveau d'écart** (`r = 1`) |
| Choix de la tuile | aléatoire pondéré | aléatoire pondéré, multiplié par **`SAME_BONUS` (10) par voisine décidée ayant la même tuile**, et par un **facteur d'équilibre** qui ramène chaque tuile vers sa part cible |
| Sortie | la grille de tuiles | hauteurs de base des tuiles, puis **5 passes de flou**, **suppression des pics/creux**, et une **règle de pente** (aucune cellule à plus de `max_step` au-dessus de sa voisine la plus basse) |

## 4. Approche

- **Un facteur à la fois.** Chaque expérience modifie une seule chose par rapport à la
  configuration de référence (le vrai `wfc.py`) et laisse le reste intact. Les interactions entre
  facteurs ne sont pas testées (voir les limites).
- **Mêmes graines.** Chaque configuration est lancée sur les graines 1 à 100, cartes de
  64 x 64. Le générateur aléatoire reçoit la même valeur de graine pour chaque configuration :
  elles sont donc comparées sur les mêmes graines.
- **Remplacer, pas retirer, le cœur.** L'entropie et la propagation ne peuvent pas être
  retirées : l'entropie est donc *remplacée* (Shannon, aléatoire, balayage ligne par ligne,
  inversée) et la règle d'adjacence est *relâchée ou resserrée*, jusqu'à « aucune règle » (la
  propagation ne fait alors plus rien).
- **Vérification de la référence.** L'étude utilise une copie modifiable du générateur. Elle
  vérifie que sa chaîne de calcul des hauteurs donne exactement le même terrain que `wfc.py` sur
  les mêmes grilles de tuiles, et sur 100 graines la référence obtient 0,719 contre 0,717 pour
  `wfc.generate()` lui-même (même algorithme, flux aléatoire différent).
- **Mesures.** Moyenne sur 100 graines (l'écart-type est dans le JSON et sur la figure) :
  - `fitness` : le score du projet (`search.py`), de 0 à 1 (mélange 0,3, douceur 0,4,
    absence de cellules isolées 0,15, zone d'apparition plate 0,15), et ses quatre termes ;
  - `avg step` : écart moyen de hauteur entre voisines ; `max jump` : plus grand écart ;
  - `spikes` : cellules plus hautes ou plus basses que leurs quatre voisines ;
  - `patch` : taille moyenne des régions connexes d'une même tuile (grand = paysage cohérent) ;
  - `tile-mix error` : distance entre les tuiles utilisées et les parts voulues (0 = comme voulu) ;
  - parts `water / land / mountain`, `relief` (écart-type des hauteurs), contradictions
    (redémarrages), temps d'exécution.
  - la fitness « brute » (raw) est le score des hauteurs de base des tuiles avant tout
    post-traitement.

## 5. Résultats

Référence : fitness **0,719** (écart-type 0,041), pente moyenne 0,61, régions de 19,5 cellules,
erreur de mélange des tuiles 0,12, parts eau 21 % / terre 72 % / montagne 7 %. Le mélange cible
est 30 / 55 / 15. **Aucune exécution, dans aucune configuration, n'a rencontré de contradiction**
(0 redémarrage sur 2700 exécutions).

### 5.1 Fonction d'entropie ([figure](img/study_entropy.png))

| Entropie | fitness | pente moy. | région | erreur mélange | eau/terre/montagne |
|---|---|---|---|---|---|
| **moins d'options (la nôtre)** | **0,719** | 0,61 | 19,5 | 0,12 | 21 / 72 / 7 % |
| Shannon (pondérée) | 0,666 | 0,74 | 19,5 | 0,37 | 9 / 64 / 27 % |
| cellule au hasard | 0,653 | 0,78 | 4,4 | 0,19 | 12 / 88 / 0 % |
| plus d'options d'abord | 0,646 | 0,77 | 3,1 | 0,21 | 9 / 91 / 0 % |
| balayage (ligne par ligne) | 0,748 | 0,46 | 36,3 | 0,19 | 16 / 80 / 4 % |

- **L'ordre est ce qui fait les régions.** Effondrer d'abord la cellule la plus contrainte, que
  ce soit par le nombre d'options ou par l'entropie de Shannon, donne des régions d'environ 19 à
  20 cellules. L'ordre aléatoire ou l'ordre inversé donne 3 à 4 cellules, c'est-à-dire du bruit,
  et presque aucune montagne (0 %) : mêmes règles et mêmes poids, mais les cellules sont décidées
  avant que leurs voisines aient façonné leurs options.
- **Shannon est aussi cohérente mais déséquilibrée.** Même taille de région que le comptage,
  mais le mélange est bien moins bon (27 % de montagne, 9 % d'eau) et les scores varient plus
  (écart-type 0,064 contre 0,041). Une raison possible est que l'entropie de Shannon pondérée
  favorise les cellules dont les options sont dominées par une tuile lourde ; cela n'a pas été
  testé dans cette étude. Notre choix par comptage convient bien à nos huit tuiles ordonnées.
- **Le balayage obtient un score plus élevé (0,748) mais la carte est fausse d'une manière que
  le score ne voit pas.** La figure montre des traînées diagonales : une direction fixe laisse
  une empreinte visible. La fitness n'a aucun terme pour la direction, elle la préfère donc.
  C'est une limite de la métrique, pas un mérite du balayage.

### 5.2 Règle d'adjacence ([figure](img/study_adjacency.png))

| Règle | fitness | pente moy. brute | tuiles utilisées | région | pics | eau/terre/montagne |
|---|---|---|---|---|---|---|
| même tuile seulement (r = 0) | 0,810 | 0,00 | 1,0 | 4096 | 0 | une seule tuile par carte |
| **± 1 niveau (la nôtre)** | **0,719** | **1,14** | 8,0 | 19,5 | 2,5 | 21 / 72 / 7 % |
| ± 2 niveaux | 0,675 | 2,12 | 8,0 | 11,4 | 11,0 | 28 / 69 / 3 % |
| ± 3 niveaux | 0,663 | 2,79 | 8,0 | 8,1 | 17,0 | 24 / 75 / 1 % |
| aucune règle (r = 7) | 0,638 | 4,43 | 8,0 | 4,5 | 19,1 | 5 / 95 / 0 % |

- **La règle fixe la raideur du terrain brut.** La pente moyenne brute (avant post-traitement)
  croît 1,14 ; 2,12 ; 2,79 ; 4,43 à mesure que la règle se relâche, et la qualité de la carte
  finale baisse avec elle, de 0,719 à 0,638, car le post-traitement a plus à réparer.
- **Sans règle, le WFC n'est qu'un remplissage aléatoire pondéré** : régions de 4,5 cellules,
  pas de montagnes.
- **`r = 0` donne le meilleur score et le pire terrain.** La première tuile effondrée se
  propage à toute la carte : une seule tuile par carte (1,0 tuile utilisée sur les 100
  exécutions), un monde parfaitement plat. Il obtient 0,81 parce que la fitness récompense la
  platitude (douceur 1,00, zone d'apparition 0,84) et que seul son terme de mélange (0,45)
  s'y oppose. C'est un vrai défaut de notre fonction de fitness, révélé par cette étude : une
  carte plate peut la tromper.
- `r = 1` est la règle la plus lâche qui garde la pente brute proche de 1 tout en utilisant les
  huit tuiles.

### 5.3 Nos ajouts au choix de la tuile ([figure](img/study_choice.png))

| Variante | fitness | région | erreur mélange | tuiles utilisées | eau/terre/montagne |
|---|---|---|---|---|---|
| **référence** (poids, bonus 10, équilibre) | **0,719** | 19,5 | 0,12 | 8,0 | 21 / 72 / 7 % |
| poids uniformes | 0,538 | 29,1 | 0,75 | 6,3 | 48 / 8 / 44 % |
| sans facteur d'équilibre | 0,643 | 27,9 | 0,59 | 5,5 | 38 / 39 / 23 % |
| sans poids, bonus ni équilibre | 0,584 | 4,2 | 0,55 | 7,1 | 45 / 29 / 26 % |

Bonus de même tuile (`SAME_BONUS`), le reste comme dans la référence :

| bonus | 1 (désactivé) | 3 | 5 | **10** | 20 | 30 | 100 |
|---|---|---|---|---|---|---|---|
| fitness | 0,677 | 0,694 | 0,707 | **0,719** | 0,696 | 0,647 | 0,584 |
| taille des régions | 3,1 | 8,6 | 12,4 | 19,5 | 28,6 | 35,3 | 43,9 |
| erreur de mélange | 0,13 | 0,11 | 0,11 | 0,12 | 0,22 | 0,36 | 0,68 |
| part de montagne | 2 % | 3 % | 4 % | 7 % | 19 % | 27 % | 38 % |

- **Les poids sont le choix isolé le plus important.** Les rendre égaux est le pire changement
  de toute l'étude (0,719 à 0,538) : la carte devient 48 % d'eau et 44 % de montagne, avec 8 %
  de terre. Les poids sont ce qui encode le mélange voulu.
- **Le facteur d'équilibre empêche une tuile de tout envahir.** Sans lui l'erreur de mélange
  passe de 0,12 à 0,59 et seulement 5,5 tuiles sur 8 apparaissent en moyenne. Le score varie
  le plus (écart-type 0,097).
- **Le bonus de même tuile arbitre entre bruit et blocs.** La taille des régions croît
  régulièrement avec le bonus (3 à 44 cellules). Le mélange reste correct jusqu'à 10, puis se
  dégrade : à 30 la carte a 27 % de montagne et 29 % d'eau, à 100 elle est à 46 % d'eau et 17 %
  de terre. La fitness est maximale à 10 parmi les valeurs essayées (3, 5, 10, 20, 30, 100) ;
  10 est donc une bonne valeur, mais l'optimum entre 5 et 20 n'a pas été résolu plus finement.
- Poids, bonus et équilibre fonctionnent ensemble : retirer les trois (0,584) est presque aussi
  mauvais que la pire suppression isolée, et la taille des régions retombe au niveau du bruit (4,2).

### 5.4 Post-traitement ([figure](img/study_post.png))

| Variante | fitness | terme douceur | pente moy. | saut max | falaises | pics | relief |
|---|---|---|---|---|---|---|---|
| **référence** (5 passes, pics, règle de pente, max_step 2) | **0,719** | 0,62 | 0,61 | 2,0 | 0 % | 2,5 | 5,90 |
| aucun | 0,566 | 0,27 | 1,14 | 7,0 | 16,6 % | 24,7 | 6,58 |
| 0 passe de flou | 0,681 | 0,54 | 0,85 | 2,0 | 0 % | 25,1 | 5,64 |
| 1 / 2 passes | 0,686 / 0,696 | 0,56 / 0,57 | 0,80 / 0,74 | 2,0 | 0 % | 18,1 / 11,4 | 5,70 / 5,84 |
| 10 passes de flou | 0,742 | 0,66 | 0,51 | 2,0 | 0 % | 0,3 | 5,88 |
| sans suppression des pics | 0,719 | 0,62 | 0,61 | 2,0 | 0 % | 9,8 | 5,90 |
| sans règle de pente | 0,693 | 0,55 | 0,62 | 4,3 | 2,1 % | 0,0 | 6,12 |
| max_step 1 | 0,729 | 0,66 | 0,52 | 1,0 | 0 % | 8,9 | 5,12 |
| max_step 3 | 0,691 | 0,55 | 0,62 | 3,0 | 2,2 % | 0,1 | 6,10 |

- **Le post-traitement vaut +0,153 de fitness.** Sans lui, les hauteurs brutes des tuiles ont
  des falaises sur 16,6 % des paires de voisines et des sauts allant jusqu'à 7 blocs ; le terme
  de douceur tombe de 0,62 à 0,27. Seule la *combinaison* donne le résultat de référence.
- **La règle de pente est ce qui garantit la pente.** Avec elle, aucun saut ne dépasse
  `max_step` par construction (le plus grand saut moyen est 2,0 pour `max_step` 2, 1,0 pour 1,
  3,0 pour 3). Sans elle, il reste des sauts de 4,3 en moyenne et 2,1 % de falaises, même après
  cinq flous.
- **Le flou réduit régulièrement la pente moyenne** (0,85 ; 0,80 ; 0,74 ; 0,61 ; 0,51 pour 0, 1,
  2, 5, 10 passes) et la fitness monte avec elle (0,681 à 0,742). Il n'aplatit pas la carte :
  le relief (dispersion des hauteurs) reste entre 5,6 et 5,9 de 0 à 10 passes, car le flou
  n'adoucit que les bords des tuiles, et les montagnes restent (parts de 4 % à 8 %).
- **La suppression des pics ne change pas le score (0,719 dans les deux cas) mais retire
  environ 7 des 10 pics d'une cellule par carte** (9,8 à 2,5). C'est cosmétique pour la fitness
  et visible en 3D.
- **`max_step` est un réglage direct de la pente.** 1 donne un terrain plus doux (fitness
  0,729) au prix des montagnes : seulement 2 % de la carte, contre 7 % avec 2 et 8 % avec 3 (des
  sommets de 35 blocs demandent des pentes d'au moins 2 pour être atteints depuis les plaines).
  La fitness préfère la carte plus douce même si son mélange est moins bon : encore un signe que
  le score favorise le doux plutôt que le varié.

## 6. Conclusions

1. **Les trois parties du cœur ont chacune un rôle différent.** L'entropie (ou tout ordre
   « le plus contraint d'abord ») fait les *régions* ; la règle d'adjacence limite la *raideur*
   du terrain brut ; les poids et l'équilibre fixent *quelle fraction* de la carte prend chaque
   type de terrain. Dégrader l'une des trois baisse le score et abîme la propriété qu'elle
   contrôle (taille des régions, raideur, mélange). La seule exception, l'ordre en balayage,
   obtient un meilleur score mais ajoute un artefact directionnel visible.
2. **Deux ajouts, les poids et le facteur d'équilibre, comptent plus que les parties
   classiques.** Les poids uniformes sont le pire changement isolé. Le WFC classique laisse le
   mélange de tuiles à l'exemple ; dans un générateur sans exemple, ce sont les poids qui doivent
   le dire.
3. **Notre post-traitement est nécessaire, pas décoratif.** Le WFC au niveau des tuiles donne
   des terrasses et des falaises ; la règle de pente est la seule pièce qui rend vraie la
   garantie de pente.
4. **Chaque paramètre a une plage de bon fonctionnement.** `SAME_BONUS` de 5 à 10 garde le
   mélange (à partir de 20 il commence à se déséquilibrer) ; plus de passes de flou lissent
   toujours davantage (la fitness ne le pénalise pas et le relief est conservé) ; `max_step`
   arbitre entre douceur et montagnes (1 les perd, 2 et 3 les gardent).
5. **La fonction de fitness a des trous.** Une carte plate d'une seule tuile obtient le meilleur
   score de tous (0,81) ; un ordre en balayage avec des traînées diagonales bat la référence.
   Toute comparaison future doit lire la fitness avec le terme de mélange, la taille des
   régions et les images à côté, pas seule.
6. **Les contradictions ne sont jamais survenues.** Avec l'adjacence à un niveau et tous les
   réglages testés, la propagation n'a jamais vidé une cellule : la logique de redémarrage n'a
   donc jamais été exercée.

## 7. Limites

- Un facteur à la fois : les interactions (par exemple le bonus combiné à une règle d'adjacence
  plus lâche) n'ont pas été testées.
- 100 graines, une taille de carte (64 x 64), un jeu de tuiles. Rien ici ne dit comment les
  résultats évoluent à une autre échelle.
- Une seule valeur cache la dispersion : plusieurs différences sont petites devant l'écart-type
  (environ 0,04). Le JSON conserve la fitness par graine ; la sortie console indique aussi sur
  combien des 100 graines une variante a battu la référence.
- La fitness est celle du projet et favorise les cartes plates et douces, comme le montrent les
  sections 5.2 et 5.1. Elle mesure les objectifs affichés, pas la beauté.
- Les explications marquées « une raison possible » sont des hypothèses ; elles n'ont pas été
  testées.
