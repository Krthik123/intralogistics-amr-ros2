# Shared card: p10 setup and document files

These files hold no logic of their own: documents, a package list and the demo runner. One short card covers them (Robo `CLAUDE.md` rule of 2026-11-27); every code, config, example and test file has its own card in this folder. Written 2026-11-29 (POC2 backlog Q14), in the copy inside the POC2 branch.

| File | What it is | Why it exists |
|---|---|---|
| `README.md` | Read-me: install, run, test | First page a reader opens |
| `SPEC.md` | The job and the done checks D1 to D7 | The contract the build was judged against; D3 and D6 run from `projects/p10-amr-quote/` (fixed 2026-11-29) |
| `BUILD_REPORT.md` | Build history per card, with test counts at build time | History; its "73 passed" is from the build day (79 after the 2026-11-29 fixes) |
| `PC_CHECKS.md` | Checks that need the PC (Gazebo) | Append-only; the 2026-11-29 note says to run its `cd` steps in brackets |
| `requirements.txt` | Package ranges: pytest, PyYAML, jsonschema | `pip install -r requirements.txt` for the plain-Python core |
| `demo/demo_script.md` | The 3-minute demo, shot by shot | What is on screen and which command each shot runs |
| `demo/run_demo.sh` | Runs the demo shots in order; stops at the first failure, except shot 2 (empty rupees) which must exit with status 2 | Proves the refusal still works every time the demo runs |

What breaks: a demo that passes shot 2 with status 0 would mean a quote was printed from empty rupee values; `run_demo.sh` stops on that.
