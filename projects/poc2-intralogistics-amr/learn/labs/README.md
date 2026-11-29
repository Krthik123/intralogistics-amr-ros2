# Break-it labs for POC2 (steps 3 to 9)

**Written 2026-11-29 by night Flow 2, round 3. The simulator labs (steps 3-6 and 8) are NOT RUN:** no simulator was started to write them. The plain-Python labs marked "run 2026-11-29" in the table (7.1-7.3, 9.1-9.3) were run on the PC. "What you will see" is what the files and the Nav2 docs predict; check it live and correct the sheet when it differs.

A break-it lab = break one setting on purpose, watch what goes wrong, put it back, then find the lines that explain it. Each lab changes a **copy** of a file inside the container (`/tmp/...`), never the file in git, so "restore" is just "start that part again without the copy".

| Sheet | Step | Labs |
|---|---|---|
| [step3-nav2-break-it.md](step3-nav2-break-it.md) | 3. Nav2: 10 goals and a stop | 3.1 huge inflation radius, 3.2 no obstacle layer, 3.3 Collision Monitor zone shrunk |
| [step4-factory-break-it.md](step4-factory-break-it.md) | 4. Factory stations | 4.1 a station inside a shelf, 4.2 a station given in world coordinates instead of map coordinates |
| [step5-docking-break-it.md](step5-docking-break-it.md) | 5. Missions and docking | 5.1 dock target moved 0.5 m, 5.2 the docking server not started |
| [step6-fleet-order-break-it.md](step6-fleet-order-break-it.md) | 6. VDA 5050 order from the dashboard | 6.1 wrong serial number, 6.2 order with a node action, 6.3 pause then resume keeps the order, 6.4 empty MQTT_HOST |
| [step7-quote-break-it.md](step7-quote-break-it.md) | 7. Factory quote (plain Python, run 2026-11-29) | 7.1 a busier factory, 7.2 a sourced number changed without its source, 7.3 the wage changed |
| [step8-real-log-break-it.md](step8-real-log-break-it.md) | 8. Real lidar log through SLAM | 8.1 no laser link, 8.2 no --clock, 8.3 a 500-line log |
| [step9-ship-break-it.md](step9-ship-break-it.md) | 9. One start command and the video | 9.1 bad isolation values, 9.2 a second demo, 9.3 factory video order (these three run 2026-11-29), 9.4 demo beside make sim, 9.5 waits too short |

## Start the stack (every lab)

Run from `projects/poc2-intralogistics-amr/`. **Every terminal** first sets the same isolation values, so all parts find each other and nothing talks to another simulator on the PC (ROS 2 docs: "ROS 2 nodes on the same domain can freely discover and send messages to each other, while ROS 2 nodes on different domains cannot." https://github.com/ros2/ros2_documentation/blob/jazzy/source/Concepts/Intermediate/About-Domain-ID.rst ; Gazebo: GZ_PARTITION "Specifies a partition name for all the nodes declared inside this process." https://gazebosim.org/api/transport/13/envvars.html).

```bash
export ROS_DOMAIN_ID=42 GZ_PARTITION=poc2-demo
RUN="docker compose -f ../poc-shared/docker-compose.yml run --rm -e ROS_DOMAIN_ID=$ROS_DOMAIN_ID -e GZ_PARTITION=$GZ_PARTITION amr bash -c"
ROS="cd /ros2_ws && source /opt/ros/jazzy/setup.bash && source install/setup.bash"
```

These are written out (not `make sim`) on purpose: on `build/poc-24h` the make targets do not pass the two values yet; on `build/poc2-flow2` they do (`make sim` = the same values).

| Terminal | Command |
|---|---|
| T1 simulator | `xhost +local:docker && $RUN "$ROS && ros2 launch amr_bringup sim.launch.py"` |
| T2 localization | `$RUN "$ROS && ros2 launch amr_bringup localize.launch.py"` |
| T3 Nav2 | `$RUN "$ROS && ros2 launch amr_bringup nav.launch.py"` (the labs replace this line) |
| T4 commands | `$RUN "$ROS && <the lab's command>"` |

Build the workspace once before (`$RUN "cd /ros2_ws && source /opt/ros/jazzy/setup.bash && colcon build --symlink-install"`). After the lab: Ctrl-C in each terminal, then `xhost -local:docker`.

Frames used below. **Map frame** = the frame of the saved map and of every goal. **World frame** = Gazebo's coordinates in `worlds/warehouse.sdf`. The saved map was built by SLAM starting at the robot's spawn point (world 0, -4, facing +x), so **map (x, y) = world (x, y + 4)**. Check from `maps/warehouse.yaml`: origin y -1.085 plus 203 rows x 0.05 m = 9.065, and the hall's walls are at world y -5 and +5, which is map y -1 and 9.

## Sources

Nav2 parameter quotes are from the Nav2 docs source, branch `rolling`, read 2026-11-29 (https://github.com/ros-navigation/docs.nav2.org, folder `docs/configuration_and_development/configuration_guide/`). The PC runs Jazzy (navigation2 1.3.13 in the image); the parameters quoted here exist in Jazzy's own files, but a Rolling-only parameter could differ. The old page addresses (`docs.nav2.org/configuration/packages/...`) returned 404 on 2026-11-29.
