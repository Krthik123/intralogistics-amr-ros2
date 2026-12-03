# POC2 portfolio draft: resume bullets, GitHub README hero, LinkedIn post

**Draft, 2026-11-29, night Flow 2 (backlog Q16). Nothing here is posted, pushed or sent.** Karthik chooses what goes
out, and when. The research input is `docs/research/offers-2026-11/B-portfolio-resume-github.md` in the main repo
(read 2026-11-29); the rules it gives are quoted where they are used below.

**The honesty rule for every line here:** only two things have run live on the PC: the simulator with its lidar
(10.04 Hz, 2026-11-08) and the SLAM map (gate P2-2, 2026-11-08). Navigation, missions, docking and the fleet link
pass their tests without a simulator but have **never driven the robot**. Each bullet says which kind of proof it
has. An interviewer who asks "did it drive?" must get the true answer, and a bullet that overclaims costs more
than it gains (research file, section 3: "Ask candidates to walk through the architecture or code logic of one of
their projects ... candidates with fabricated profiles tend to grow evasive").

**Test count used below:** run on the PC 2026-11-29, plain Python, no simulator:
`python3 -m pytest projects/poc2-intralogistics-amr/tests .../amr_mission/test .../amr_tests/test_nav_config.py .../amr_tests/test_docking.py -q`
gave **204 passed, 2 skipped, 2 failed**; the 2 failures are `tests/test_radish_to_bag.py`, which needs the
`rosbags` library (not installed; that install waits for Karthik's yes).

## 1. Resume bullets (pick 4-6)

Rules from the research file, section 2: one page, single column, and for a student with no internship
"Education > Projects > Work Experience > Skills". Target roles (Robo memory, 2026-11-27): field engineering and
integration in manufacturing automation, so the bullets lead with integration, safety and cost.

Project line: **Factory parts robot (AMR), ROS 2 Jazzy, Nav2, Gazebo, Docker, MQTT / VDA 5050, Python** - GitHub link + video link.

| # | Bullet | Proof (commit or test) | Live or test-only | Restudy before an interview |
|---|---|---|---|---|
| 1 | Built a simulated warehouse AMR on ROS 2 Jazzy and Gazebo Harmonic, in Docker on a PC with an AMD GPU (no NVIDIA); mapped the 16 x 10 m hall with slam_toolbox and an EKF fusing wheel odometry and IMU, the robot returning within 4 cm of its start. | `a372151` (gate P2-2: "walls and 6 shelves, robot back within 4 cm"), `7911b37` (lidar `/scan` 10.04 Hz) | **Live on the PC** | `learn/RESTUDY-steps-1-3.md`, step 2 |
| 2 | Configured Nav2 for a differential-drive robot with keepout and speed zones, a Collision Monitor slow/stop layer and an auto-docking server; found and fixed two safety gaps: recovery motions skipping the Collision Monitor, and a robot-front distance that disagreed with the robot model. | `51d6845` (recoveries remapped through the smoother and Collision Monitor), `7c837b2` (one source of truth for the robot front); 38 tests pass, 2 skipped, in `amr_tests/test_nav_config.py` (13) and `test_docking.py` (25) (run 2026-11-29) | Test-only (navigation gate P2-3 not yet run) | `learn/RESTUDY-steps-1-3.md` step 3, `learn/DECISION-docking-safety.md` |
| 3 | Wrote a VDA 5050 3.0.0 bridge between a FastAPI fleet dashboard and Nav2 over MQTT; an end-to-end test sends a dashboard order through an in-memory broker to a Nav2 goal and checks every message against the official JSON schemas. | `64daea2` (`tests/test_vda5050_e2e.py`, 12 tests), `7f65105` (last will set to `CONNECTION_BROKEN` as the official schema requires) | Test-only (step 6 live run waits for the image rebuild) | `learn/RESTUDY-steps-6-9.md` step 6, `learn/reading/` messages guide |
| 4 | Designed the pick-up, drop-off, dock mission as a state machine with configurable retry and skip rules, kept free of ROS so all 23 cases run in plain Python; the mission node is written to log the measured docking error in metres (not yet run). | `e45f351`; `amr_mission/test/test_mission_logic.py` (23 tests) | Test-only (gate P2-4 not yet run) | `learn/RESTUDY-steps-4-5.md` steps 4c and 5 |
| 5 | Costed the robot for an Indian factory with assumed prices (not a vendor quote): a fleet simulator sizes the robots, a charger planner sizes the chargers, every input is marked sourced or assumed (6 of 39 sourced) and each sourced number is checked against its cited line; result: 2 robots pay back in 247 months at 2 shifts, 6 days and minimum wage, under 36 months only at 3 shifts, above-minimum pay and a 40 % cheaper robot (35 months at 6 days, 29 at 7). | `c758146` (whole-token source check), `2f1eb46` (charger sim runs every shift); 53 tests in `tests/test_factory_quote.py` (25) and `test_business_case.py` (28) (run 2026-11-29); page `quote/factory-quote.md` | **Runs on the PC today** (`make quote`) | `learn/RESTUDY-steps-6-9.md` step 7, `learn/labs/step7-quote-break-it.md` |
| 6 | Kept the build reviewable: 204 automated tests that need no simulator, a one-command demo with per-run ROS and Gazebo isolation and a lock against two demos sharing the fleet topics, and AI code review (CodeRabbit) with 36 findings triaged (12 on POC2's own code, 24 on two copied projects): 29 fixed with tests, 3 real ones written down for later, 4 false alarms. | `ad569db` (demo lock), `c524592` and `d61c76d` (review notes: 12 + 13 + 11 findings) | Tests run on the PC; the demo itself not yet run | `learn/labs/step9-ship-break-it.md`, `learn/NIGHT-REVIEW.md` |

Short forms for a one-line Skills row: ROS 2 (Jazzy), Nav2, slam_toolbox, robot_localization (EKF), Gazebo Harmonic,
Docker, MQTT, VDA 5050, Python, pytest, FastAPI, Git.

**Be ready to say how it was built.** Most of the code was written by AI coding tools, directed, reviewed and tested
by Karthik, who explains each part from its algorithm card and diagram (Robo `CLAUDE.md`, rule of 2026-11-04). Say it
plainly if asked; the explaining is the proof.

## 2. GitHub README hero section

Rules from the research file, section 3: "Every pinned repo must feature: 1. A 1-sentence overview + a 10-second demo
GIF at the top of the README. 2. System Architecture / Node Graph diagram. 3. Reproducible build instructions".
The GIF does not exist yet (step 9 video). The draft below is for the top of `README.md` when step 9 ships; it is
not applied, because Flow 1 edits `README.md` on `build/poc-24h`.

````markdown
# Factory parts robot (AMR) in simulation

A ROS 2 robot that carries parts from a machine to an assembly line and docks on its charger,
taking jobs from a fleet dashboard in the VDA 5050 standard, with a rupee quote for an Indian factory.

<!-- 10-second GIF here: dashboard order -> robot drives -> docks (from the step 9 video) -->

| What | Status |
|---|---|
| Gazebo hall, lidar, SLAM map | Runs on the PC (robot back within 4 cm of its start) |
| Nav2 with keepout/speed zones, Collision Monitor, docking | Tests pass; live navigation test pending |
| Mission: pick-up -> drop-off -> dock, retries | Tests pass; 5-cycle live run pending |
| Dashboard -> MQTT -> VDA 5050 bridge -> Nav2 | End-to-end test with official schemas passes; live run pending |
| Quote: robots, chargers, payback in rupees | Runs today: `make quote` |

```mermaid
flowchart LR
    D["Dashboard"] -->|VDA 5050 order, MQTT| B["Bridge"]
    B -->|one station at a time| N["Nav2"]
    M["Mission"] -->|goals, dock| N
    N -->|wheel commands| G["Gazebo robot"]
    G -->|lidar, odometry, IMU| L["EKF + SLAM / AMCL"]
    L -->|where am I| N
    B -->|state every second| D
```

**Run it:** `make build` (Docker image), then `make demo` (one command: sim, localization, Nav2, bridge, dashboard; not yet run
end to end). Tests without a simulator: `python3 -m pytest tests -q`. What is not real yet: the "pending" rows in the table above.
````

## 3. LinkedIn project post (draft, not posted)

About 185 words. Post it only with the repo link and the video, after step 9; until then the numbers below are true
but the robot has not driven a mission.

> I am building a factory parts robot, in simulation first, to learn how mobile robots are deployed in Indian plants.
>
> What runs today: a ROS 2 robot in Gazebo that maps a 16 x 10 m hall with SLAM and returns within 4 cm of its start.
> What is built and tested, not yet driven: Nav2 with keepout and slow zones and a Collision Monitor, a pick-up ->
> drop-off -> dock mission with retries, and a VDA 5050 bridge so a fleet dashboard can send it jobs over MQTT.
> 204 automated tests run without the simulator, including one that checks every fleet message against the official
> VDA 5050 schemas.
>
> The part that surprised me was the money. The robot averaged 0.21 m/s on real legs, not its 0.5 m/s limit, so the
> plant needs three robots. With the sourced minimum wage and assumed robot costs that takes 1,830 months to pay back,
> and even three shifts, higher pay and a 40 % cheaper robot need 47 months.
> Utilisation, not the robot, decides the business case.
>
> Next: the live navigation tests and a video. Repo: <link>. If you deploy AMRs in a plant, I would like to learn
> what breaks first on the floor.

## Accuracy pass (backlog Q19, 2026-11-29)

Every bullet, hero line and post line was checked against the cited commits, a fresh test run (204 passed, 2 skipped,
2 need rosbags; per file: nav-config 13, docking 25 + 2 skipped, end-to-end 12, mission 23, quote 25, business case
28) and `quote/factory-quote.md`. What changed:

| Where | Was | Now | Why |
|---|---|---|---|
| Bullet 1 | "closing the loop within 4 cm", "on an AMD GPU" | robot "returning within 4 cm of its start", "PC with an AMD GPU" | `a372151` says "robot back within 4 cm"; compose mounts all of `/dev/dri`, so which GPU Gazebo used was not measured |
| Bullet 2 | 31 tests | 38 pass, 2 skipped | pytest run today (13 + 25) |
| Bullet 4 | "the robot logs its measured docking error" | "the mission node is written to log ... (not yet run)" | `mission.py:82` `measure_dock_error` exists but has never run against a robot |
| Bullet 5 | "every rupee input is tied to a cited source line" | inputs marked sourced or assumed, 6 of 39 sourced, prices assumed | `quote/factory-quote.md` line 3: "33 of 39 inputs are assumed"; added 2 robots, 6 days and the 35/29-month cells (grid lines 44-45) |
| Bullet 5 | 35 tests | 53 tests | pytest run today (25 + 28) |
| Bullet 6 | "the real ones fixed" | 29 fixed, 3 real ones written down, 4 false alarms; 24 of the 36 were on copied projects | `c524592` (7 fixed, 2 written down, 3 false), `d61c76d` (13 fixed; 9 fixed, 1 written down, 1 false) |
| README hero | "map closes within 4 cm"; `make demo` with no caveat; "see the list below" (no list existed) | "robot back within 4 cm"; demo "not yet run end to end"; points to the pending rows | same sources; the demo has never run |
| LinkedIn post | "every rupee input tied to a source" | "the sourced minimum wage and assumed robot costs" | same as bullet 5 |

Checked and left as is: the 10.04 Hz lidar (`7911b37`), the EKF fusing `/odom` and `/imu` (`config/ekf.yaml` 17, 27,
started in mapping by `e2f6c42`), the 16 x 10 m hall (`worlds/factory.sdf` 36), the 247-month base case and the
VDA 5050 end-to-end test (12 tests, `64daea2`).

## Open questions

- Which GitHub account and repo name will hold POC2 (the research file suggests curating the existing account, not a
  new one)? The README hero and the post use `<link>` until then.
- Post on LinkedIn before or after the live navigation gate (P2-3)? This draft assumes after step 9.
