# Morning decisions: 8 yeses POC2 is waiting on

Written 2026-11-29 about 06:10 IST (backlog Q20). Nothing below has been done. Each row: what it is, what happens on
yes and on no, the cost, my recommendation, and the sentence to type. Times and sizes marked "estimate" were not measured.

**Suggested order:** 1 (docking A) → 2 (stopPause) → 3 (merge) → 4 (image + venv + preflight) → 5 (Intel log) → 6 (buyer brief).
Items 1-3 cost no download; 4-5 are the only installs and downloads.

## 1. Docking safety: option A

- **What:** while docking, the robot's speed commands skip your slow/stop zones (Nav2's own default, `learn/DECISION-docking-safety.md`). Option A writes Nav2's docking collision check and a 0.15 m/s speed cap into `config/docking.yaml`, with a test.
- **Yes:** the ready-made branch `build/poc2-docking-optiona` (backlog Q21) is merged into `build/poc2-flow2`. Interview line: "I capped docking speed and kept the docking controller's own collision check; a product needs a safety lidar with muting fields."
- **No:** the defaults stay unwritten (collision check on by default, speed cap unchecked). Options B/C/D are in the note.
- **Cost:** 2 minutes to merge, 0 disk. **Recommend: yes.**
- **Type:** "Apply option A from the docking safety note by merging build/poc2-docking-optiona into build/poc2-flow2."

## 2. The pause commands are backwards

- **What:** the bridge treats `stopPause` as "stop the robot", but in VDA 5050 `stopPause` is the **resume** command and `startPause` is the pause command (VDA 5050 3.0.0 section 6.2.3, read 2026-11-29 from https://raw.githubusercontent.com/VDA5050/VDA5050/3.0.0/VDA5050_EN.md: startPause "Activates the pause mode", stopPause "Deactivates the pause mode", reported as `paused: true` / `paused: false`). Today a fleet manager's resume halts the robot and its order freezes; its pause is answered FAILED; `paused` is never set (`learn/labs/step6-fleet-order-break-it.md` lab 6.3, `bridge.py` 33 and 131-133). Corrected 2026-11-29 (Q24 CodeRabbit review): the first version of this item had the two meanings reversed too.
- **Yes, follow the standard (my pick):** `startPause` stops the robot and sets `paused: true`; `stopPause` clears `paused` and sends the current station goal again; tests for pause then resume, and for a resume with no pause.
- **No:** leave it; the live step 6 demo just must not send either pause command.
- **Cost:** about 1-2 hours with tests (estimate), 0 disk. **Recommend: follow the standard.**
- **Type:** "Fix the pause commands to follow VDA 5050: startPause pauses and sets paused, stopPause resumes, with tests."

## 3. Merge this branch into Flow 1's branch

- **What:** bring tonight's 92 commits on `build/poc2-flow2` into `build/poc-24h` (local only, nothing pushed). Flow 1's branch has not moved since `f0da486`, so the rehearsal found 0 conflicts (`learn/MERGE-REHEARSAL.md`).
- **Yes:** a local merge commit on `build/poc-24h`, then the no-simulator tests run on the result. Undo: `git reset` to `f0da486` before anything else lands.
- **No:** the branches drift; every Flow 1 commit makes the later merge harder.
- **Cost:** about 10 minutes incl. tests, 0 disk. **Recommend: yes, after items 1-2** so they ride along.
- **Type:** "Merge build/poc2-flow2 into build/poc-24h locally, run the tests, and do not push."

## 4. Step 6 installs: image rebuild (A1), dashboard venv and PC test libraries (A2), version preflight (A3)

- **What:** the fleet link needs paho-mqtt 2.x. Ubuntu's apt package is 1.6.1, which lacks `CallbackAPIVersion`, so the bridge would stop at start-up (`learn/STEP6-LIVE-CHECKLIST.md`). A1 adds `pip install paho-mqtt==2.2.0` to the Docker image. A2 makes one venv on the PC (`~/.venvs/poc2-dashboard`) for the dashboard; adding `amqtt` and `rosbags` to it also covers the "PC test libraries" yes (today `test_dashboard.py` and `test_broker_roundtrip.py` cannot even load: no `fastapi`, no `paho`). A3 makes `demo.sh` check the paho version, not just the import (no install).
- **Yes:** step 6 can run live (dashboard order → robot drives), the first time the robot moves under the fleet link; the 4 PC test files that need these libraries can run (`test_dashboard.py`, `test_broker_roundtrip.py`, `test_join_e2e.py`'s broker case, `test_radish_to_bag.py`).
- **No:** step 6 and the video stay blocked; outreach must keep saying "not yet driven".
- **Cost:** image rebuild about 5-10 minutes, a few tens of MB (pip and its packages); venv about 100-150 MB (estimates). A3: 20 minutes. **Recommend: yes to all three.**
- **Type:** "Apply A1, A2 and A3 from the step 6 checklist, include amqtt and rosbags in the venv, and rebuild the image."

## 5. Step 8: download the Intel Research Lab log

- **What:** a real robot's laser + odometry log (16.4 MB, CC BY) converted to a ROS 2 bag by `tools/radish_to_bag.py`, so SLAM runs on real data, not only the simulator. Needs `rosbags` (covered by item 4's venv).
- **Yes:** download to `data/radish/` (never committed), convert, play into slam_toolbox; 2 failing tests (`test_radish_to_bag.py`) start passing.
- **No:** step 8 stays "written, not run"; the portfolio has no real-data line.
- **Cost:** 16.4 MB download, about 30 minutes to convert and map (estimate). URL is from the cartographer_ros script, unverified on the PC. **Recommend: yes, after item 4.**
- **Type:** "Download the Intel log and run step 8."

## 6. Buyer brief: three questions (`quote/BUYER-BRIEF-draft.md`)

| Question | Recommend | Why |
|---|---|---|
| Keep Sona Comstar (old quotes) or swap in Dixon? | Keep Sona until a Dixon-specific quote is found | A sourced old quote beats an unsourced new name |
| Use the Sakar Robotics link to Uno Minda as a warm route? | No for now; outreach stays with robot makers | Fixed goal is offers by 2027-01-15, not sales |
| Is the brief for the job track or a sales track? | Job track: buyer awareness in interviews | Same goal |

- **Cost:** 0. **Type:** "Buyer brief: keep Sona, robot makers only, job track."

## Already decided, no action
- Outreach and LinkedIn post are drafts; nothing is sent until step 9 (repo + video). Q19 made every line say "tested, not yet driven" where true.
