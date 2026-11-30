"""Regenerate the four Gatepass diagrams (needs Graphviz `dot` and matplotlib).

    python docs/make_diagrams.py
"""

from __future__ import annotations

import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = "DejaVu Sans"
HEAD = f'bgcolor="white"; node [fontname="{FONT}", fontsize=11]; edge [fontname="{FONT}", fontsize=9, color="#54657a"];'

USE_CASE = f"""digraph usecase {{ rankdir=LR; {HEAD}
  fan [label="Fan", shape=box, style="rounded,filled", fillcolor="#DCEBFF"];
  org [label="Organizer", shape=box, style="rounded,filled", fillcolor="#FFE3DC"];
  door [label="Door scanner", shape=box, style="rounded,filled", fillcolor="#E6E6EE"];
  node [shape=ellipse, style=filled, fillcolor="white", color="#026CDF"];
  a1 [label="Search and filter events"]; a2 [label="Pick seats on the map"]; a3 [label="Pay inside the 8 minute hold"]; a4 [label="Tickets with QR, transfer, refund"]; a5 [label="Waitlist, saved events, reviews"];
  node [color="#D1410C"];
  b1 [label="Create and publish events"]; b2 [label="Ticket types, presales, promo codes"]; b3 [label="Sales reports and payouts"]; b4 [label="Orders and refunds, comps"]; b5 [label="Team and venues"];
  c1 [label="Scan tickets at the door"];
  fan -> a1; fan -> a2; fan -> a3; fan -> a4; fan -> a5; org -> b1; org -> b2; org -> b3; org -> b4; org -> b5; door -> c1; org -> c1;
}}"""

DATA_FLOW = f"""digraph dfd {{ rankdir=LR; {HEAD}
  user [label="Fan or organizer", shape=box];
  web [label="Browser app\\n(HTML, CSS, JS)", shape=ellipse, style=filled, fillcolor="#DCEBFF"];
  api [label="JSON API\\n(47 routes)", shape=ellipse, style=filled, fillcolor="#BDF2DB"];
  hub [label="GatepassHub\\nrules R1-R20", shape=ellipse, style=filled, fillcolor="#FDF3D2"];
  db [label="SQLite\\n23 tables", shape=cylinder, style=filled, fillcolor="#E6E1D0"];
  user -> web [label="clicks"]; web -> api [label="fetch"]; api -> hub [label="call"]; hub -> db [label="SQL"]; db -> hub; hub -> api; api -> web [label="JSON"];
}}"""

ACTIVITY = f"""digraph act {{ rankdir=TB; {HEAD} node [shape=box, style="rounded,filled", fillcolor="white", color="#026CDF"];
  subgraph cluster_u {{ label="Fan"; style=filled; fillcolor="#EEF5FF"; a1 [label="Open an event"]; a2 [label="Choose seats or quantities"]; a3 [label="Enter details and pay"]; a4 [label="Show the QR at the door"]; }}
  subgraph cluster_s {{ label="System"; style=filled; fillcolor="#EAF8F1"; b1 [label="R5, R17: sale window and presale code"]; b2 [label="R1, R2: hold the seats for 8 minutes"]; b3 [label="R3, R4, R7, R8: limits, promo, fee"]; b4 [label="R12: ticket checks in once"]; }}
  a1 -> b1 -> a2 -> b2 -> a3 -> b3 -> a4 -> b4;
}}"""

def render_dot(name: str, src: str) -> None:
    path = os.path.join(HERE, name + ".dot")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(src)
    subprocess.run(["dot", "-Tpng", "-Gdpi=130", path, "-o", os.path.join(HERE, name + ".png")], check=True)


def sequence() -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    actors = ["Fan", "Browser", "API", "GatepassHub", "SQLite"]
    msgs = [(0, 1, "pick seats, press Get tickets"), (1, 2, "POST /api/hold"), (2, 3, "hold()"), (3, 4, "INSERT holds, hold_items"), (4, 3, "token"), (3, 2, "cart with 8 min timer"), (2, 1, "JSON"), (0, 1, "press Pay now"), (1, 2, "POST /api/checkout"), (2, 3, "checkout()"), (3, 4, "orders, tickets, fees"), (3, 2, "order code"), (2, 1, "JSON"), (1, 0, "tickets with QR")]
    fig, ax = plt.subplots(figsize=(11, 7))
    for i, a in enumerate(actors):
        ax.text(i, 0.3, a, ha="center", fontsize=11, bbox=dict(boxstyle="round", fc="#E4E6FF", ec="#545BFE"))
        ax.plot([i, i], [0, -len(msgs) - 0.5], color="#9ca3af", lw=1, ls="--")
    for n, (a, b, t) in enumerate(msgs):
        y = -n - 0.5
        ax.annotate("", xy=(b, y), xytext=(a, y), arrowprops=dict(arrowstyle="->", color="#545BFE"))
        ax.text((a + b) / 2, y + 0.1, t, ha="center", fontsize=9)
    ax.set_xlim(-0.5, 4.5)
    ax.set_ylim(-len(msgs) - 1, 1)
    ax.axis("off")
    fig.savefig(os.path.join(HERE, "03-sequence-diagram.png"), dpi=130, bbox_inches="tight")


if __name__ == "__main__":
    render_dot("01-use-case-diagram", USE_CASE)
    render_dot("02-activity-diagram", ACTIVITY)
    render_dot("04-data-flow-diagram", DATA_FLOW)
    sequence()
