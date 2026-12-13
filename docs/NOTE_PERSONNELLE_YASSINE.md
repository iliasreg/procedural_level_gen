# Note personnelle : Yassine El Mesbahy

**BROUILLON à corriger par Yassine.** Les faits git et les chiffres sont tirés du dépôt et des
exécutions. Les phrases sur ce que tu comprends, le travail en binôme et tes réflexions doivent
être vraies pour toi : modifie ce qui ne l'est pas et remplis chaque `[...]`.

## 1. Ce que j'ai fait (d'après l'historique git)

| Date | Commit | Contenu |
|---|---|---|
| 23 nov. | Python heatmap prototype | comparaison Perlin / Simplex / automates cellulaires 3D |
| 30 nov. | README constructif | guide court d'installation Godot |
| 30 nov. - 1er déc. | Constructif plus lisse | règles de sol, sommets planifiés, flou, suppression des pics (voir `CONTRIBUTION_YASSINE.md`) |
| 7 déc. | Wave Function Collapse | générateur WFC, adoucissement, eau plate sur fond rocheux |
| 12 déc. | WFC dans la comparaison | notation avec la fitness d'Ilias, touche 5, rejeu de l'effondrement |
| 13 déc. | Documentation | contribution, étude d'ablation du WFC, README |

[Yassine : comment avez-vous travaillé tous les deux ? Qui proposait quoi, à quelle fréquence
changiez-vous de rôle, qu'avez-vous fait ensemble devant l'écran ? Les consignes demandent un
travail en binôme sans répartition des tâches ; l'historique seul ressemble à une répartition par
fichier.]

## 2. Les décisions que j'ai prises

- Lisser le constructif avec des sommets planifiés plutôt que d'ajouter du bruit.
- Choisir le WFC comme méthode à comparer, avec des tuiles qui sont des niveaux de hauteur.
- Demander que l'eau soit plate mais que la profondeur de la mer soit gardée (fond rocheux).
- Demander que le WFC soit noté comme les autres algorithmes et visible dans le visualiseur.
- Demander une étude où l'on retire ou remplace chaque partie du WFC pour mesurer son effet.

## 3. Ce que je sais expliquer (repères dans le code)

- **Boucle WFC :** `collapse()` dans `algorithms/wfc.py`. Observer la cellule qui a le moins de
  tuiles possibles, choisir une tuile selon les poids, propager (`COMPAT`), recommencer en cas de
  contradiction.
- **Adjacence :** `COMPAT[t]` autorise la tuile `t` et ses deux niveaux voisins.
- **Entropie :** nombre de tuiles encore possibles, rangé en seaux (`buckets`).
- **Choix de la tuile :** poids x bonus `SAME_BONUS` par voisine identique x facteur d'équilibre
  `(part x faites + 1) / (utilisées + 1)`.
- **Des tuiles aux hauteurs :** `heights_from_base()` : flou, suppression des pics, règle de
  pente jusqu'à stabilité.
- **Constructif lisse :** `generate_with_peaks()` dans `algorithms/constructive.py` (dérive
  calme, copie de voisine, prédiction par plan, cône guide, `blur()`, `remove_spikes()`).
- **Étude :** `algorithms/wfc_study.py` : une copie du WFC où chaque partie est interchangeable,
  lancée sur 100 graines.

## 4. Résultats que je dois pouvoir défendre

- WFC : fitness 0,739 sur 10 graines contre 0,730 pour le constructif ; il bat le constructif
  sur 5 graines sur 10 ; faible sur la douceur (0,63) et la zone d'apparition (0,56).
- Constructif lissé : fitness 0,635 à 0,717, pics isolés par carte de 396 à 0,2.
- Étude d'ablation (100 graines, référence 0,719) :
  - l'ordre « le plus contraint d'abord » fait les régions (19,5 cellules contre 3 à 4 avec un
    ordre aléatoire ou inversé) ;
  - des poids uniformes sont le pire changement (0,538) : les poids fixent le mélange de terrains ;
  - le post-traitement vaut +0,153 ; seule la règle de pente garantit la pente maximale ;
  - une carte plate d'une seule tuile obtient la meilleure fitness (0,81) : la fonction de
    fitness peut être trompée ;
  - aucune contradiction sur 2700 exécutions.
- Limites : un facteur à la fois, une taille de carte, une explication (Shannon) non testée.

## 5. Retour sur le travail (points de départ, à reformuler)

- **Ce qui a bien marché :** le WFC donne des paysages cohérents avec des régions, et l'étude
  a montré le rôle de chaque pièce par des mesures plutôt que par intuition.
- **Ce qui s'est mal passé :** premiers WFC trop bosselés et déséquilibrés (tout en eau ou sans
  montagnes) ; murs verts sous l'eau ; le WFC reste en dessous de la recherche sur notre score.
- **Ce que j'ai appris :** [...]
- **Ce que je ferais ensuite :** WFC guidé par la fitness, zone d'apparition imposée.
- **Assistant IA :** [Yassine : décris honnêtement ce que l'assistant a écrit et ce que tu as
  vérifié ou compris toi-même ; voir la déclaration du README.]

## 6. Questions auxquelles je dois être prêt

- Pourquoi l'entropie est-elle ici un simple nombre de tuiles, et pas l'entropie de Shannon ?
- À quoi servent le bonus de même tuile et le facteur d'équilibre ? Que se passe-t-il sans eux ?
- Pourquoi un post-traitement ? Pourquoi la règle de pente est-elle la seule à garantir la pente ?
- Pourquoi une carte plate bat-elle la fitness ? Que dit cela de la fonction de score ?
- Qu'est-ce qu'une contradiction en WFC, et pourquoi n'en avons-nous jamais eu ?
- Quelles parties ont été écrites avec un assistant IA, et peux-tu les expliquer sans lui ?
- Quelles sont les limites éthiques d'une fonction de fitness écrite à la main ?
