# Learning path - POC2 Intra-logistics AMR

This file says what to read, in which order, while the code is built. Karthik learns from the algorithm cards and diagrams, not from the code itself.

## Reading order

1. `README.md` - what the POC does and what is not real yet.
2. `learn/overview.md` - one diagram of the whole robot stack (not on the branch yet).
3. The cards in `learn/algorithms/`, one per node, launch file and config file, in the order a mission runs: bringup (simulation launch, EKF, localisation), navigation (Nav2 parameters, Collision Monitor), docking, mission, VDA 5050 bridge, then the launch tests.
4. `learn/algorithms/Makefile.md` - what each `make` target runs (written by B4).
5. `learn/COVERAGE.md` - which card covers each file in this folder (100% mapped); `learn/algorithms/setup-files.md` covers the build markers, saved maps and documents.

## Status of the cards

| Card | Written by | Status |
|---|---|---|
| `learn/algorithms/Makefile.md` | B4 | merged; B9's version was not taken (FIX-B9), so B4's card is the only one |
| the other cards in `learn/algorithms/` | B4, B5, B6, B11 | merged |

## Rule for every card

Each card has six sections: Purpose, Inputs and outputs, Algorithm (numbered steps, each with a `file.py:function` pointer), Parameters and decisions, What breaks, and a Mermaid diagram. `projects/poc-shared/tools/check_learning_coverage.py` fails when a card is missing a section or a pointer does not resolve. Run it from the repository root.
