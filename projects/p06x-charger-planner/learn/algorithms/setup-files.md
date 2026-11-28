# Shared card: p06x setup and document files

These files hold no logic of their own: documents, a package list, an ignore rule and a one-line demo runner. One short card covers them (Robo `CLAUDE.md` rule of 2026-11-27); every code, config and test file has its own card in this folder. Written 2026-11-29 (POC2 backlog Q14), in the copy inside the POC2 branch.

| File | What it is | Why it exists |
|---|---|---|
| `README.md` | Read-me: install, run, test, demo results | The first page a reader opens; its result tables are rerun numbers (last rerun 2026-11-29 after the CodeRabbit fixes) |
| `SPEC.md` | The job, the done checks, what is not real yet | The contract the build was judged against |
| `BUILD_REPORT.md` | How and when it was built, check results at build time | History; numbers in it are from the build day, not after later fixes |
| `requirements.txt` | Exact package versions for Python 3.12 | `pip install -r requirements.txt` gives the same test run on any PC |
| `.gitignore` | Ignores `results/` | The demo writes its JSON and HTML there; generated files are not committed |
| `demo/run_demo.sh` | Runs `python3 -m charger_planner.cli` on `contracts/decisions.yaml`, writing `results/demo_result.json` and `results/demo_report.html` | One command for the demo; uses `.venv/bin/python` if it exists, else `python3` |

What breaks: an old number copied from `BUILD_REPORT.md` into a quote (use `README.md` or rerun); deleting `.gitignore` commits large generated reports.
