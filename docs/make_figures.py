"""Figures de la documentation, tracées depuis data/search_results.json.

    python docs/make_figures.py          # écrit docs/figures/maps.png et curves.png
"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import BoundaryNorm, ListedColormap

HERE = os.path.dirname(os.path.abspath(__file__))
data = json.load(open(os.path.join(HERE, "..", "data", "search_results.json")))
res, curves, summ = data["results"], data["curves"], data["summary"]
OUT = os.path.join(HERE, "figures")
os.makedirs(OUT, exist_ok=True)

SEA, MOUNTAIN = 12, 28
COL = {"constructive": "#2aa198", "hill_climbing": "#d9830f", "genetic": "#7a4fe0", "genetic_no_crossover": "#d6457f", "wfc": "#c0392b"}
NAME = {"constructive": "Base constructive", "hill_climbing": "Escalade", "genetic": "Algorithme génétique",
        "genetic_no_crossover": "Génétique sans croisement", "wfc": "Wave Function Collapse"}
plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False})

# --- maps: one seed, same random start for both searches (seen from above, shaded by class)
colors = ["#2f66c8", "#d9cb8f", "#7fbf4d", "#3f8a33", "#8b8b92", "#f4f6ff"]
cmap = ListedColormap(colors)
norm = BoundaryNorm([-1, SEA, SEA + 3, 20, MOUNTAIN, 34, 41], len(colors))
panels = [("Départ aléatoire (meilleur de 30)", res["hill_climbing"][0]),
          ("Escalade", res["hill_climbing"][-1]),
          ("Algorithme génétique", res["genetic"][-1]),
          ("Base constructive", res["constructive"][0]),
          ("Wave Function Collapse", res["wfc"][-1])]
fig, axes = plt.subplots(1, 5, figsize=(9.0, 2.1))
for ax, (title, snap) in zip(axes, panels):
    ax.imshow(np.array(snap["grid"]), cmap=cmap, norm=norm, interpolation="nearest")
    ax.set_title(f"{title}\nfitness {snap['fitness']:.3f}".replace(".", ","), fontsize=8)
    ax.axis("off")
fig.subplots_adjust(left=0.01, right=0.99, top=0.8, bottom=0.01, wspace=0.06)
fig.savefig(os.path.join(OUT, "maps.png"), dpi=200)
plt.close(fig)

# --- curves: mean over the seeds, band = +-1 standard deviation
fig, ax = plt.subplots(figsize=(3.7, 2.4))
x = np.linspace(0, data["evals"], len(curves["genetic"]["mean"]))
for k in ("genetic_no_crossover", "genetic", "hill_climbing"):
    m, s = np.array(curves[k]["mean"]), np.array(curves[k]["std"])
    ax.fill_between(x, m - s, m + s, color=COL[k], alpha=0.18, lw=0)
    ax.plot(x, m, color=COL[k], lw=1.8, label=NAME[k])
b = summ["constructive"]
ax.axhline(b["mean"], color=COL["constructive"], ls="--", lw=1.3, label="Base (moyenne)")
ax.axhspan(b["mean"] - b["std"], b["mean"] + b["std"], color=COL["constructive"], alpha=0.12, lw=0)
w = summ["wfc"]   # WFC has no evaluation budget: one pass, so its score is a flat line
ax.axhline(w["mean"], color=COL["wfc"], ls="-.", lw=1.3, label="WFC (une passe)")
ax.axhspan(w["mean"] - w["std"], w["mean"] + w["std"], color=COL["wfc"], alpha=0.10, lw=0)
ax.set_xlabel("évaluations de la fitness")
ax.set_ylabel(f"fitness (moyenne de {len(data['seeds'])} graines)")
ax.set_xticks([0, 100000, 200000])
ax.set_xticklabels(["0", "100k", "200k"])
ax.set_ylim(0.2, 1.0)
ax.grid(alpha=0.25)
ax.legend(frameon=False, loc="lower right", fontsize=7)
fig.tight_layout(pad=0.4)
fig.savefig(os.path.join(OUT, "curves.png"), dpi=200)
plt.close(fig)
print("wrote", sorted(os.listdir(OUT)))
