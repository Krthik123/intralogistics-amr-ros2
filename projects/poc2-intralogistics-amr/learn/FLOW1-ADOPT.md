# What Flow 1 should take from `build/poc2-flow2`

Written 2026-11-29 by night Flow 2 (round 5, job 15). One page, in ship-plan step order. Nothing here is merged; every item waits for Karthik's yes.

**Easiest route: merge the whole branch, not single commits.** The merge rehearsal (`learn/MERGE-REHEARSAL.md`) found 0 conflicts against `build/poc-24h f0da486`, and every no-simulator test passes on the merged copy. Picking single commits (`git cherry-pick`) is possible but most commits also edit `learn/COVERAGE.md` and the cards, so picks will conflict there.

**Read this first: the isolation change.** After commit `3108c40`, every `make` target starts its containers with `ROS_DOMAIN_ID=42` and `GZ_PARTITION=poc2-demo` (the "room number" ROS 2 and Gazebo use to find each other). A simulator started before the merge runs in the old default room, so it will not see nodes started after the merge. Stop everything and start it again with the new targets, all at once.

## Take before any step: fixes that make the tests run in Docker

| Commit | What it does | Why Flow 1 needs it |
|---|---|---|
| `f2ceec1` | `amr_mission` names pytest as its test runner | Without it `colcon test` finds 0 tests and fails the package |
| `c07284e`, `19e1f41` | Nav launch, mission and their tests read `POC_DECISIONS`, the variable docker-compose sets | Inside the container the nav launch (Collision Monitor zones) and the mission could not find `decisions.yaml` |
| `9d31618` | Comment fix: `python3-paho-mqtt` resolves on Jazzy | Fact for step 6 |
| `3108c40`, `dd100af` | `build-ws`, `sim`, `slam`, `localize`, `test`, `demo` share one `ROS_DOMAIN_ID` / `GZ_PARTITION`; `make ids` checks them | Two simulators on one PC can no longer drive each other's robot |
| `7f298b3`, `7679597`, `ffdfab4`, `d0daf74`, `63ee785` | Cards for SLAM, map drive, setup files; `learn/COVERAGE.md` | Step 2 re-explain reads these cards |

## Step 3. Nav2: 10 goals and a stop

- Commits: the isolation commits above (the navigation test then runs in its own room).
- Lab sheet: [`labs/step3-nav2-break-it.md`](labs/step3-nav2-break-it.md): huge inflation radius, no obstacle layer, Collision Monitor zone shrunk.

## Step 4. Factory stations

- Commit `9319728`: a **new** world `worlds/factory.sdf` (machines, assembly line, station pads, same collision boxes as the warehouse so the saved map stays valid), `config/factory_stations.yaml`, `mission_factory.yaml`, and a test that every station sits in free space on the map. The current warehouse world is unchanged.
- Why: step 4's "done when" is "world and mission use factory station names". This is a draft: Karthik decides whether Flow 1 adopts it.
- Lab sheet: [`labs/step4-factory-break-it.md`](labs/step4-factory-break-it.md): a station inside a shelf, world vs map coordinates.

## Step 5. Five missions with docking

- Commits `c5504b1`, `bfa1509`, `5b996bb`: `nav.launch.py` starts the `opennav_docking` docking server (launch argument `use_docking`, on by default), the lifecycle manager activates it, the dock pose matches the world's charger, and `use_docking:=false` can never leave the manager waiting. `test_docking.py` checks all of it without a simulator (18 tests pass in the image).
- Why: without a docking server the mission hangs at the dock step, so step 5 cannot finish.
- Lab sheet: [`labs/step5-docking-break-it.md`](labs/step5-docking-break-it.md): dock target moved 0.5 m, docking server not started.

## Step 6. The dashboard order drives the robot

- Commit `c7025c2`: `MQTT_HOST` / `MQTT_PORT` override the broker address in `mqtt_topics.json` (the contract file is unchanged). 18 tests.
- Why: the bridge in the container must reach the broker by its compose name, not the address in the shared file.
- Still blocking, not on this branch: the image has no `paho-mqtt`, so `vda_bridge` fails at import. The fix (add `python3-paho-mqtt` to `docker/Dockerfile` and rebuild) is an install and needs Karthik's yes.
- Lab sheet: none yet.

## Step 7. The factory quote

- Commits `125577a` (p10 quote and p06x charger planner copied in unchanged), `fb03480`, `b103a15` (quote tool, `make quote`, cards), `a0e7c34` (real Indian prices and wages with sources), `9f5d77f` (charger at the real dock), `185c8f1`, `4926e31` (business case: 54 scenarios, break-even wage and shifts).
- Why: step 7's "done when" is one quote page: `quote/factory-quote.md`, built by `make quote`. Result: 2 robots, 1 charger; payback 247 months at the legal minimum wage, 29 months in the best case.
- Lab sheet: none (no simulator in this step); the quote page itself traces every number to an input line.

## Step 9. Ship

- Commits `87147f5`, `a92f46e` (`README-ship-draft.md`: one start command, how to run each demo, "what is not real yet"), `23548b5`, `aaf287a`, `d317a41` (`make demo` and `make demo-video`, both with `--dry-run`, never run yet), `0e5b6e9` (CI file `.github/workflows/poc2-tests.yml`, not pushed).
- Why: step 9 needs one start command, an honest README and a video; these are written and dry-run tested, waiting for a live run after steps 3 to 6 pass.
- Lab sheet: none yet.

## Not for Flow 1

- Step 8 (real lidar recording): research only, in `night-report-flow2.md` Round 5; the download needs Karthik's yes.
- `poc-study/humanoid-intralogistics/research-open-items-2026-11-29.md`: humanoid desk research, no code.
