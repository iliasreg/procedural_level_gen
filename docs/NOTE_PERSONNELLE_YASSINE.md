# Note personnelle : Yassine El Mesbahy

**BROUILLON à corriger par Yassine.** Les faits git et les chiffres sont tirés du dépôt et des
exécutions ; le reste doit être vrai pour toi.

## 1. Ce que j'ai fait (d'après l'historique git)

| Date | Commit | Contenu |
|---|---|---|
| 23 nov. | Python heatmap prototype | comparaison Perlin / Simplex / automates cellulaires 3D |
| 30 nov. | README constructif | guide court d'installation Godot |
| 30 nov. - 1er déc. | Constructif plus lisse | règles de sol, sommets planifiés, flou, suppression des pics (voir `CONTRIBUTION_YASSINE.md`) |
| 7 déc. | Wave Function Collapse | générateur WFC, adoucissement, eau plate sur fond rocheux |
| 12 déc. | WFC dans la comparaison | notation avec la fitness d'Ilias, touche 5, rejeu de l'effondrement |
| 13 déc. | Documentation | contribution, étude d'ablation du WFC, README |

**Comment nous avons travaillé :** nous nous retrouvions chaque lundi. Chacun présentait son
avancement et expliquait à l'autre ce qu'il avait fait, puis nous décidions ensemble des tâches
à faire et nous nous les répartissions.

## 2. Les décisions que j'ai prises

- Lisser le constructif avec des sommets planifiés plutôt que d'ajouter du bruit.
- Choisir le WFC comme méthode à comparer, avec des tuiles qui sont des niveaux de hauteur.
- Rendre l'eau plate tout en gardant la profondeur de la mer (fond rocheux).
- Noter le WFC comme les autres algorithmes et l'afficher dans le visualiseur.
- Mener une étude où l'on retire ou remplace chaque partie du WFC pour mesurer son effet.

## 3. Retour sur le travail (points de départ, à reformuler)

- **Ce qui a bien marché :** le WFC donne des paysages cohérents avec des régions, et l'étude
  a montré le rôle de chaque pièce par des mesures plutôt que par intuition.
- **Ce qui s'est mal passé :** premiers WFC trop bosselés et déséquilibrés (tout en eau ou sans
  montagnes) ; murs verts sous l'eau ; le WFC reste en dessous de la recherche sur notre score.
- **Ce que j'ai appris :** plusieurs algorithmes de génération de terrain, comment les adapter
  à un besoin, et comment ajouter des règles pour affiner le résultat d'après les tests.
- **Ce que je ferais ensuite :** génération infinie du terrain, comparaison des algorithmes dans
  ce cadre, apparition de créatures ; WFC guidé par la fitness.
- **Assistant IA :** voir la déclaration du README.

## 4. Questions auxquelles je dois être prêt

- Pourquoi l'entropie est-elle ici un simple nombre de tuiles, et pas l'entropie de Shannon ?
- À quoi servent le bonus de même tuile et le facteur d'équilibre ? Que se passe-t-il sans eux ?
- Pourquoi un post-traitement ? Pourquoi la règle de pente est-elle la seule à garantir la pente ?
- Pourquoi une carte plate bat-elle la fitness ? Que dit cela de la fonction de score ?
- Qu'est-ce qu'une contradiction en WFC, et pourquoi n'en avons-nous jamais eu ?
- Quelles sont les limites éthiques d'une fonction de fitness écrite à la main ?
