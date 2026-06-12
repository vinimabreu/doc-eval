"""Render docs/architecture.png. Run: python docs/make_diagram.py"""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

PURPLE = "#6E56CF"
DARK = "#1F1B2E"
LIGHT = "#F4F1FB"
RED = "#D94A4A"
GREEN = "#3D9A6B"

fig, ax = plt.subplots(figsize=(12.5, 7.2), dpi=150)
ax.set_xlim(0, 100)
ax.set_ylim(0, 60)
ax.axis("off")
fig.patch.set_facecolor("white")


def box(x, y, w, h, title, sub="", face=LIGHT, edge=PURPLE, title_c=DARK):
    ax.add_patch(FancyBboxPatch((x, y), w, h,
                                boxstyle="round,pad=0.6,rounding_size=1.2",
                                facecolor=face, edgecolor=edge, linewidth=1.8))
    cy = y + h / 2
    if sub:
        ax.text(x + w / 2, cy + 1.5, title, ha="center", va="center",
                fontsize=11.5, fontweight="bold", color=title_c)
        ax.text(x + w / 2, cy - 2.2, sub, ha="center", va="center",
                fontsize=8.2, color="#555555")
    else:
        ax.text(x + w / 2, cy, title, ha="center", va="center",
                fontsize=11.5, fontweight="bold", color=title_c)


def arrow(x1, y1, x2, y2, color=PURPLE, label="", lx=0, ly=0):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>",
                                 mutation_scale=16, linewidth=1.8,
                                 color=color))
    if label:
        ax.text((x1 + x2) / 2 + lx, (y1 + y2) / 2 + ly, label, ha="center",
                fontsize=8.2, color=color, fontstyle="italic")


# Top row: corpus -> extractor -> normalizer -> field scorer
box(2, 44, 20, 12, "synthetic corpus", "50 invoices, 5 layouts,\nexact by construction")
box(30, 44, 19, 12, "extractor", "rules baseline or\nClaude, one interface")
box(57, 44, 16, 12, "normalizer", "dates, money,\ncurrencies")
box(81, 44, 17, 12, "field scorer", "accuracy + P/R\nper field")
arrow(22, 50, 30, 50)
arrow(49, 50, 57, 50)
arrow(73, 50, 81, 50)

# Golden set: written by the generator, read by the scorer
box(2, 24, 20, 11, "golden.json", "the corpus generator\nwrote the answers")
arrow(12, 44, 12, 35)
arrow(22, 29.5, 81, 42.5, label="expected values, normalized the same way",
      ly=-3.5)

# Scorer outputs
box(81, 22, 17, 11, "run.json", "every metric,\nevery failure")
box(53, 22, 16, 11, "report", "layout breakdown,\nworst documents")
arrow(89.5, 44, 89.5, 33)
arrow(81, 27.5, 69, 27.5)

# Gate row
box(8, 3, 22, 12, "baseline.json", "committed scores of\nthe current extractor")
box(38, 3, 24, 12, "RELEASE GATE", "candidate vs baseline,\nmetric by metric",
    face="#FDECEC", edge=RED)
arrow(30, 9, 38, 9)
arrow(87, 22, 56, 15, color=RED, label="candidate run", lx=9, ly=1.2)
arrow(62, 9, 73, 9, color=GREEN)
ax.text(85.5, 9, "exit 0: release\nexit 1: blocked", ha="center", va="center",
        fontsize=9.5, color=GREEN, fontweight="bold")

ax.text(50, 58.5, "doc-eval: field-level evaluation and release gate "
                  "for document extraction",
        ha="center", fontsize=13.5, fontweight="bold", color=DARK)

plt.savefig("docs/architecture.png", bbox_inches="tight", facecolor="white")
print("wrote docs/architecture.png")
