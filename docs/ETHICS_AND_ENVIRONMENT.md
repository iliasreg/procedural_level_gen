# Empreinte écologique et éthique du projet

**Auteurs :** Ilias Reguig, El Mesbahy Yassine.

## 1. Ce que le projet calcule

- Aucun réseau de neurones n'est entraîné, aucun jeu de données n'est utilisé et aucun GPU n'intervient : la partie IA est une recherche (escalade, algorithme génétique) qui note des terrains avec une fonction écrite à la main.
- L'empreinte est donc celle d'un petit calcul sur le processeur d'un ordinateur portable, et non celle d'un entraînement de modèle, qui est le poste lourd de la plupart des projets d'IA (centres de calcul, grands jeux de données, entraînements répétés).
- Nous n'avons pas mesuré la consommation électrique, donc nous ne donnons aucun chiffre d'énergie ni de carbone.

## 2. Ce que les expériences disent de l'efficacité

Les comparaisons ci-dessous comptent des évaluations de la fonction de fitness, non des durées.

- **La recherche coûte bien plus de calcul que les règles.** Le générateur constructif remplit la grille en une seule passe ; une exécution de recherche évalue la fitness 200 000 fois. La recherche ne vaut ce coût que si l'on veut des propriétés que les règles ne contrôlent pas (ici le mélange eau / terre / montagne : 1,00 avec la recherche, 0,71 avec les règles).
- **L'essentiel du gain arrive tôt.** Sur les courbes moyennes des 10 graines, l'algorithme génétique dépasse la base (0,73) vers 8 000 évaluations et atteint 0,849 à 30 000, contre 0,870 à 200 000. **S'arrêter à 30 000 évaluations réduirait le calcul de 85 % pour environ 0,02 de fitness** ; l'escalade en demande davantage (0,833 à 30 000, 0,886 à 200 000). Le budget de 200 000 sert à comparer équitablement ; il n'est pas nécessaire.
- **L'algorithme génétique est la méthode la moins efficace ici.** À budget d'évaluations égal, il atteint 0,870 contre 0,886 pour l'escalade, et retirer le croisement ne change rien (0,872) : dans ce problème, la population ajoute de la mécanique sans bénéfice.
- **La reproductibilité évite des calculs inutiles.** Les résultats sont déterministes : les figures des documents sont redessinées à partir de `data/search_results.json`, sans relancer l'expérience (`docs/make_figures.py`).

<img src="ethique_comparaisons.png" style="width:100%">

*Figure : A, score du mélange eau / terre / montagne (moyenne de 10 graines) ; B, fitness moyenne selon le nombre d'évaluations (le point marque 30 000 évaluations) ; C, fitness finale de chaque graine, avec moyenne et écart type.*

## 3. Éthique et impact sociétal

- **Le goût de qui est dans le terrain.** La fonction de fitness (cible de mélange 30 / 55 / 15, zone de départ plate, pentes douces, poids) est notre propre idée d'un bon niveau. Un générateur optimise exactement ce que nous avons écrit, donc tous les mondes qu'il produit partagent ce goût.
- **Concepteurs et emploi.** La génération procédurale peut remplacer une partie du travail de level design, ou le déplacer du placement des cases vers l'écriture d'objectifs et le jugement des résultats. Notre outil a besoin d'une personne pour définir la fonction de fitness ; il ne décide pas de ce qui est bon.
- **Données d'entraînement et droit d'auteur, si le projet va plus loin.** Nous n'entraînons rien, donc aucune œuvre de créateurs n'est copiée. Wave Function Collapse apprend à partir d'un terrain exemple, et les générateurs apprennent à partir de niveaux existants ; dans les deux cas, la licence et l'origine de ces données posent question. Les graphismes suggérés par le sujet (Pixel Adventure de PixelFrog) sont sous licence libre ; toute donnée d'entrée que nous utiliserons devra l'être aussi.
- **Usage d'un assistant IA.** Les consignes demandent que l'aide d'une IA soit déclarée et comprise. Notre assistant a écrit une part du code (la partie d'affichage des scenes sur Godot) ; nous le déclarons dans et ne pouvons revendiquer que ce que nous comprenons.
- **Jeux vidéo et énergie en général.** La génération procédurale peut livrer un petit programme au lieu de gros fichiers de ressources, ce qui économise du stockage et de l'énergie de téléchargement.
