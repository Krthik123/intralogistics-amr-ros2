---
title: POC1 and POC2 - how you learn them, see them, and finish them as your own build
created: 2026-11-05
status: draft - waiting for Karthik's answers (see Open questions)
---

# POC1 and POC2 learning plan

You learn each POC in **13 sessions** (about 2 hours each, 4 days at 8 hours a day). Every session ends with something you **saw with your own eyes on the PC** and a **Markdown file you can re-read later**. At the end you have a build log that proves every step ran on your PC, every choice in it was yours, and a screen video of both robots working.

## 1. Where the simulations run

Everything runs **on your PC**, on the processor (CPU). Nothing runs in the cloud any more except one training job on free Google Colab.

```mermaid
flowchart LR
  subgraph PC["Your PC (Ubuntu)"]
    MJ["MuJoCo window<br/>POC1 robot arm"]
    RR["Rerun window<br/>recorded episodes"]
    GZ["Gazebo window<br/>POC2 warehouse robot"]
    RV["RViz window<br/>map, lidar, path"]
    DB["Browser 127.0.0.1:8000<br/>fleet dashboard"]
    DK["Docker container<br/>ROS 2 Jazzy"]
  end
  CO["Google Colab<br/>free T4 GPU"]
  DK -->|opens| GZ
  DK -->|opens| RV
  CO -->|trained policy| MJ
```

| What you watch | Program | Which POC | Ready on your PC today? |
|---|---|---|---|
| The robot arm, table, parts and trays in 3D | MuJoCo viewer | POC1 | Yes: MuJoCo 3.17.0 is installed in `projects/poc1-omnisort-vla/.venv` |
| One recorded demonstration, frame by frame | Rerun (opened by `lerobot-dataset-viz`) | POC1 | After you record a dataset (session 3) |
| Training loss going down | Colab page in your browser | POC1 | When you run the notebook (session 3) |
| The warehouse robot driving | Gazebo | POC2 | Yes: the Docker image `robo-poc2-amr:jazzy` (7 GB) is built |
| The map being drawn, lidar dots, the planned path, the slow and stop zones | RViz | POC2 | Sessions 8 and 9 |
| Robot position, battery, mission state | Dashboard page in your browser | POC2 | Session 12 |

Words:
- **MuJoCo**: a physics simulator. It computes how the arm and parts move and draws them.
- **Gazebo**: another simulator, the one ROS 2 robots use. It simulates the warehouse robot, its wheels and its lidar.
- **RViz**: a ROS 2 window that shows what the robot *thinks*: its map, where it believes it is, the path it plans.
- **Docker container**: a sealed box with ROS 2 inside, so ROS never has to be installed on your PC itself.

## 2. The shape of every session

```mermaid
flowchart LR
  L["1 Lecture<br/>Tutor writes it as .md"] --> S["2 See it<br/>you run one command,<br/>a window opens"]
  S --> D["3 Your decision<br/>you pick one setting"]
  D --> R["4 Recall sheet<br/>one page .md"]
  R --> B["5 Build log line<br/>date, command, number"]
```

1. **Lecture.** The local Tutor (Haiku 5.5 on your PC) explains the session step by step, as a lecture. No questions, no quizzes. It **saves the lecture as a file** in `learn/lectures/` of that POC before showing it, so you can re-read it any time.
2. **See it.** You type the command yourself with `!` in the Tutor chat. A window opens. The lecture tells you exactly what you should see.
3. **Your decision.** Each session has one setting in `projects/poc-shared/contracts/decisions.yaml` that is yours to choose (for example, the size of the robot's stop zone). The Tutor shows the options and their effect; you pick; the Tutor writes your choice into the file. This is how the build becomes yours: the robot behaves the way **you** decided.
4. **Recall sheet.** The Tutor writes a one-page file in `learn/recall/`: one diagram, the five things to remember, the number you saw on the screen.
5. **Build log.** One line goes into `learn/BUILD-LOG.md` of that POC: the date, the command you ran, what you saw, the number. This file is your proof that you built and ran it.

Files you will have at the end (all Markdown):

| Folder | What is in it | Who writes it |
|---|---|---|
| `projects/poc1-omnisort-vla/learn/lectures/` and the POC2 one | One lecture per session | Tutor, saved before teaching |
| `.../learn/recall/` | One recall page per session | Tutor, after you see it run |
| `.../learn/algorithms/` | One algorithm card per code file (already written, 100+ cards) | The cloud coders, already done |
| `.../learn/BUILD-LOG.md` | Your proof: one line per session | Tutor writes what you report |
| `projects/poc-shared/contracts/decisions.yaml` | Every choice you made | Tutor writes your pick |

## 3. POC1 - the sorting robot arm (sessions 1 to 6, about 2 days)

What POC1 is: a simulated SO-101 arm (a small open-source desk arm) gets an order like "red parts to tray A, damaged to reject". A planner turns the order into steps, a learned policy (the program that moves the arm) does each step, a checker looks at the picture to see if the part landed in the right tray, and it retries if not.

```mermaid
flowchart LR
  O["Order in words"] --> P["Planner<br/>local vision model"]
  P -->|list of steps| A["ACT policy<br/>moves the arm"]
  A --> SIM["MuJoCo<br/>arm + parts"]
  SIM -->|camera picture| C["Checker"]
  C -->|wrong tray| P
  C -->|all correct| DONE["Done + metrics"]
```

| # | Session | Plan block | What you see with your eyes | Command you type (in `projects/poc1-omnisort-vla`) | Your decision | Algorithm cards to read |
|---|---|---|---|---|---|---|
| 1 | The whole picture and the scene | P1-1 | The 3D workcell: arm, table, coloured parts, three trays. You rotate it with the mouse. | `!.venv/bin/python -m omnisort.sim --view` | none (setup) | `omnisort__scene__workcell.xml`, `omnisort__sim.py` |
| 2 | The scripted teacher | P1-1 | The arm picking and placing parts by itself, 20 rounds; one result line per round | `!MUJOCO_GL=egl .venv/bin/python -m omnisort.expert --episodes 20 --seed 0 --view` | approach and grasp order (`p1_1_...`) | `omnisort__expert.py` |
| 3 | Recording the dataset, starting training | P1-2 | 5 recorded rounds replayed in the Rerun window (camera picture + joint angles over time); then the Colab loss number | `!MUJOCO_GL=egl .venv/bin/python -m omnisort.record --episodes 5 --repo-id local/omnisort-smoke --root ~/omnisort-smoke` then `!.venv/bin/lerobot-dataset-viz --repo-id local/omnisort-smoke --root ~/omnisort-smoke --episode-index 0` | number of episodes and camera views (`p1_2_...`) | `omnisort__record.py`, `notebooks__train_act_colab.ipynb` |
| 4 | Planner, checker, retry | P1-5 | The loop's log: plan, "should be in tray A but is at table", "retry 1 of 2", done | `!.venv/bin/python -m omnisort.loop --order "red parts to tray A, blue to tray B, damaged to reject" --fake --drop` | retry rule (`p1_5_retry_rule`) | `omnisort__planner.py`, `omnisort__checker.py`, `omnisort__loop.py` |
| 5 | The trained policy moves the arm | P1-3 | The arm moving by the **learned** policy, not the script; the score out of 50 trials | `!.venv/bin/python -m evals.eval_policy --policy <your-hf-name>/act-omnisort-v1 --trials 50 --seed 100 --gate` | success bar (`p1_3_success_threshold`) | `omnisort__policy_runner.py`, `evals__eval_policy.py` |
| 6 | Real photos through the same code, and the POC1 demo | P1-4 | The planner's answers on 30 real SO-101 photos; then your demo screen recording | `!.venv/bin/python -m evals.eval_realdata` (exact flags in its card) | how real frames are scored (`p1_4_...`) | `omnisort__realdata.py`, `evals__eval_realdata.py` |

Honest status before you start (from the code on the branch, 2026-11-05):
- The scripted teacher sorted every part in **17 of 20** rounds on your PC (seeds 9, 12 and 18 miss; the plan's bar is 20 of 20, and you accepted 17). The misses are a servo strength limit on far parts. You will see a miss in session 2; that is expected.
- Fixed on 2026-11-05 (branch `fix/poc1-view`, merged): the full loop now runs on the real MuJoCo scene, and both `omnisort.loop` and `evals.eval_policy` take `--view`. In session 4 also run `!MUJOCO_GL=egl .venv/bin/python -m omnisort.loop --order "red parts to tray A, blue to tray B, damaged to reject" --view` to watch a whole order (about 1.5 minutes); in session 5 add `--view` to the eval command.
- LeRobot is not installed in `.venv` yet. Before session 3, run `!make install` in `projects/poc1-omnisort-vla` (downloads a few GB).
- Session 5 needs the trained policy from Colab (about 2 to 3 hours of training that runs in the background while you do session 4).

## 4. POC2 - the warehouse robot (sessions 7 to 13, about 2 days)

What POC2 is: a simulated warehouse robot (an AMR, autonomous mobile robot) gets a job from a fleet message in the VDA 5050 standard, drives to station A, picks a tote, drives to station B, then docks on its charger. It slows down and stops for obstacles.

```mermaid
flowchart LR
  F["Fleet order<br/>VDA 5050 over MQTT"] --> BR["Bridge"]
  BR --> M["Mission<br/>A, B, dock"]
  M --> N["Nav2<br/>plan + drive"]
  N --> CM["Collision Monitor<br/>slow / stop"]
  CM --> GZ["Gazebo robot"]
  GZ -->|lidar, wheels| L["Localization<br/>AMCL + EKF"]
  L --> N
  M -->|state| BR
  BR --> DB["Dashboard"]
```

All POC2 commands run in `projects/poc2-intralogistics-amr`. Each `make` command starts the Docker container for you and opens the windows on your desktop.

| # | Session | Plan block | What you see with your eyes | Command you type | Your decision | Algorithm cards to read |
|---|---|---|---|---|---|---|
| 7 | The robot in the warehouse | P2-1 | Gazebo: the 16 m x 10 m hall, shelves, two stations, the charger, the robot; you push it forward and watch it move | `!make sim` (then the drive test in `PC_CHECKS.md` step B4-7) | none (setup) | `docker__Dockerfile`, `worlds__warehouse.sdf`, `models__amr__model.sdf`, `launch__sim.launch.py` |
| 8 | Drawing the map, knowing where it is | P2-2 | RViz: the map appearing as you drive the robot with the keyboard; then the robot's position dot on the saved map | `!make slam` (keyboard driving), then `!make localize` | what the position filter mixes (`p2_2_ekf_fuses`) | `launch__slam.launch.py`, `launch__localize.launch.py`, `config__ekf.yaml` |
| 9 | Driving to goals, slow and stop zones | P2-3 | RViz: the planned path line, the robot following it, the slow zone and stop zone shapes, the robot stopping before a box you drop in its way | the navigation launch and tests in `PC_CHECKS.md` section B11 | slow and stop distances (`p2_3_slow_and_stop_zones`) | `config__nav2_params.yaml`, `config__collision_monitor.yaml`, `maps__make_filter_masks.py` |
| 10 | Docking and the full mission | P2-4 | Gazebo: A, then B, then the charger, with the docking error printed in centimetres | the mission commands in `PC_CHECKS.md` section B5 | mission retry rule (`p2_4_mission_retry_rule`) | `amr_mission__mission_logic.py`, `config__docking.yaml` |
| 11 | A real lidar log through the same mapper | P2-5 | RViz: a map of a real building (Intel Research Lab) drawn by your same mapping code | the Radish commands in `PC_CHECKS.md` section B8 | which real log (`p2_5_real_log`) | `tools__radish_to_bag.py` |
| 12 | The fleet message and the dashboard | P2-6 | Browser at `http://127.0.0.1:8000`: the robot's position, battery and action status changing live | `!docker compose -f ../poc-shared/docker-compose.yml up broker`, then the bridge and `uvicorn dashboard.app:app --port 8000` (exact steps in the dashboard card) | what the dashboard shows (`p2_6_dashboard_robot_state`) | `amr_vda5050__bridge.py`, `amr_vda5050__messages.py`, `dashboard__app.py` |
| 13 | Both robots together, your demo | J1 | The robot docks at the arm's station, the arm sorts the tote; you screen-record both POCs | `pytest projects/poc-shared/tests/test_join_e2e.py` plus the two demos | hand-off order (`j1_hand_off_order`) | `join__join_messages.py`, `tests__test_join_e2e.py` |

Honest status: none of the POC2 commands has run on your PC yet except the image build. Some ROS settings were written without the official Nav2 pages (blocked from the cloud). When a session's command fails, the Tutor reads the error with you, says which file and line, and that fix becomes part of the lecture.

## 5. How you will know you built it

At the end of session 13 you should be able to do all of these from your own Markdown files, without the Tutor:

- Draw both loop diagrams above from memory and say what each box does.
- Open each window yourself (MuJoCo, Rerun, Gazebo, RViz, dashboard) with the commands in your build log.
- Say every choice in `decisions.yaml`, why you chose it, and what the robot did differently.
- Show the numbers you measured: expert rounds out of 20, policy score out of 50, goals reached out of 10, stop distance, docking error.
- Show your two screen videos.

## 6. Start command for the Tutor

Open a new terminal and paste:

```bash
cd ~/projects/Robo/.claude/worktrees/poc-24h && claude --model claude-haiku-5-5 "Read projects/poc-shared/learn/LEARNING-PLAN.md. Start session 1. Lecture step by step, no questions or drills. Save each lecture to the POC's learn/lectures/ before showing it, write the recall page to learn/recall/ and one line to learn/BUILD-LOG.md after I report what I saw, then commit those files on build/poc-24h (no push)."
```

## Answered (2026-11-05)

1. The two viewer gaps (full loop on the real 3D scene, viewer window for the trained policy) are written by a **separate local Haiku 5.5 coder session, not the Tutor**, on branch `fix/poc1-view` in `.claude/worktrees/poc1-view`. It is merged into the build branch before session 4.
2. **Commit after each session**: the Tutor commits the lecture, recall page and build-log line on `build/poc-24h` at the end of every session (no push unless you say so).
