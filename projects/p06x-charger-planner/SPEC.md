# Robot charger and battery planner (project 6)

Source: `docs/proposals/hundred-projects-2026-11-02.md`, section 6, "Robot charger and battery planner".

## Daily user

A fleet supervisor in a warehouse who today decides by feel when each robot goes to charge and how many chargers to buy.

## Human job replaced

Deciding, for one fleet and one shift, (a) when each robot charges and (b) how many chargers the site needs so that charging does not cost tasks. Today this is a spreadsheet or a rule of thumb.

## What the software does

Inputs: fleet size, battery model, task load, charger count range, charging policy rules. Process: a discrete-event simulation of one shift with three charging policies (threshold, opportunity, scheduled) and a baseline with no energy limit. Output: throughput lost to charging, charger utilisation, queue wait, lowest charge reached, and the recommended charger count, as JSON and a one-page HTML report.

## Demo

`bash projects/p06x-charger-planner/demo/run_demo.sh` writes `results/demo_result.json` and `results/demo_report.html`. Demo values are synthetic and listed in `contracts/decisions.yaml`.

## Done checks

1. `python3.12 -m pytest projects/p06x-charger-planner` passes with no skips (21 tests).
2. `bash projects/p06x-charger-planner/demo/run_demo.sh` exits 0 and writes both files.
3. `python3 projects/poc-shared/tools/check_learning_coverage.py` passes, including this project's 11 algorithm cards.
4. The result JSON validates against `contracts/output.schema.json` (checked in code before any file is written).
5. Every tunable in `contracts/decisions.yaml` has a value, unit, source and comment.

## What is not real yet

- No real warehouse data. Arrivals are a seeded random generator (synthetic), not a fleet log.
- Battery values are user inputs or assumptions, not datasheet values. Nothing is calibrated.
- No battery ageing (cycle or calendar), no temperature effect, no charger C-rate limit, no power sharing between chargers.
- Travel is a fixed time to the charger; no floor map, no traffic, no path planning. This is not Open-RMF or Nav2.
- Robots do not share tasks with a dispatcher; a task is taken by any idle robot that can afford it.
- Charging policies are three simple rules, not optimised schedules.
- Recommendations are only as good as the inputs; the report labels them as inputs.

## Sources

Library documentation, quoted (each with its URL):

- PyYAML: "It is not safe to call yaml.load with any data received from an untrusted source!" — https://pyyaml.org/wiki/PyYAMLDocumentation (used through `yaml.safe_load`).
- jsonschema: "If no exception is raised by validate(), the instance is valid." — https://python-jsonschema.readthedocs.io/en/stable/ (the output contract check).
- pytest: "How to parametrize fixtures and test functions" — https://docs.pytest.org/en/stable/how-to/parametrize.html (the parametrised battery tests).
- Python heapq (standard library): "This module provides an implementation of the heap queue algorithm, also known as the priority queue algorithm." — https://docs.python.org/3.12/library/heapq.html (the event queue in `charger_planner/sim.py`).

Licences: PyYAML (MIT), jsonschema (MIT), pytest (MIT), Python standard library (PSF). Quoted from the project pages; the licence lines were not separately fetched and are stated from the packages' own metadata. Downloads: none beyond `pip install` of the pinned versions in `requirements.txt` (well under 200 MB).

Battery and charger values: "user input" or "assumption" in `contracts/decisions.yaml`. No datasheet was consulted, so none is claimed.
