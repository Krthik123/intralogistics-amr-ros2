# POC2 card coverage

Every file in `projects/poc2-intralogistics-amr/` (tracked in git; `build/`, `install/`, `log/` and `learn/` itself skipped) mapped to its card. Written 2026-11-29 by the night Flow 2 session.

- Files: 80. Logic files: 53, each with its own full card and a Mermaid diagram. Setup, data and document files: 27, each with its own card or the shared card `algorithms/setup-files.md`.
- Mapped: 80 of 80 (100%). Q13 and Q14 (2026-11-29) added the cards for `tests/test_vda5050_e2e.py` (end-to-end order test), `tests/test_mqtt_goodbye.py`, `tests/test_launch_clock.py`, `tests/test_ship_draft_commands.py` (the three Q10 tests that had none) and the row for `quote/BUYER-BRIEF-draft.md` (shared card). Round 4 (2026-11-29) added `launch/nav_layout.py` and `amr_tests/test_docking.py` (job 11, docking server), and `tools/business_case.py`, `quote/scenarios.yaml`, `tests/test_business_case.py` (job 12, business case). Round 3 (2026-11-29) added `tests/test_broker_env.py` (job 6), `quote/sources.md` (job 10) and the factory draft: `worlds/factory.sdf`, `config/factory_stations.yaml`, `amr_mission/config/mission_factory.yaml`, `tests/test_factory_stations.py` (job 9). The break-it lab sheets live in `learn/labs/` (not code, no cards). Round 2 (2026-11-29) added the factory quote (step 7) and the demo scripts (step 9).
- Machine check: `python3 projects/poc-shared/tools/check_learning_coverage.py` from the repo root (every code and config file has a complete six-section card with working `file.py:function` pointers). Result on 2026-11-29 after Q14, run on a clean copy of the committed tree (`git archive HEAD projects`, so the untracked colcon `ros2_ws/build/` and `ros2_ws/install/` are left out): `learning coverage OK: 106 file(s) checked, each with a complete card` (POC1, POC2 and poc-shared together; shell scripts are not checked by it, their cards are listed here). Run in the worktree itself it also lists those build folders, which are git-ignored and not branch files.

Logic file = its content decides behaviour (code, launch, robot and world models, tuned config, build recipes). Setup file = build markers, package metadata, saved maps, documents, stock settings.

| File | Kind | Card | Diagram |
|---|---|---|---|
| `.gitignore` | setup | [setup-files.md](algorithms/setup-files.md) | - |
| `LEARNING.md` | setup | [setup-files.md](algorithms/setup-files.md) | - |
| `Makefile` | logic | [Makefile.md](algorithms/Makefile.md) | yes |
| `PC_CHECKS.md` | setup | [setup-files.md](algorithms/setup-files.md) | - |
| `README-ship-draft.md` | setup | [setup-files.md](algorithms/setup-files.md) | - |
| `README.md` | setup | [setup-files.md](algorithms/setup-files.md) | - |
| `docker/Dockerfile` | logic | [docker__Dockerfile.md](algorithms/docker__Dockerfile.md) | yes |
| `night-report-flow2.md` | setup | [setup-files.md](algorithms/setup-files.md) | - |
| `quote/BUYER-BRIEF-draft.md` | setup | [setup-files.md](algorithms/setup-files.md) | - |
| `quote/factory-quote.md` | setup | [setup-files.md](algorithms/setup-files.md) | - |
| `quote/factory_inputs.yaml` | logic | [quote__factory_inputs.yaml.md](algorithms/quote__factory_inputs.yaml.md) | yes |
| `quote/scenarios.yaml` | logic | [quote__scenarios.yaml.md](algorithms/quote__scenarios.yaml.md) | yes |
| `quote/sources.md` | setup | [setup-files.md](algorithms/setup-files.md) | - |
| `ros2_ws/.gitignore` | setup | [ros2_ws__.gitignore.md](algorithms/ros2_ws__.gitignore.md) | yes |
| `ros2_ws/src/amr_bringup/CMakeLists.txt` | setup | [ros2_ws__src__amr_bringup__CMakeLists.txt.md](algorithms/ros2_ws__src__amr_bringup__CMakeLists.txt.md) | yes |
| `ros2_ws/src/amr_bringup/config/collision_monitor.yaml` | logic | [ros2_ws__src__amr_bringup__config__collision_monitor.yaml.md](algorithms/ros2_ws__src__amr_bringup__config__collision_monitor.yaml.md) | yes |
| `ros2_ws/src/amr_bringup/config/docking.yaml` | logic | [ros2_ws__src__amr_bringup__config__docking.yaml.md](algorithms/ros2_ws__src__amr_bringup__config__docking.yaml.md) | yes |
| `ros2_ws/src/amr_bringup/config/ekf.yaml` | logic | [ros2_ws__src__amr_bringup__config__ekf.yaml.md](algorithms/ros2_ws__src__amr_bringup__config__ekf.yaml.md) | yes |
| `ros2_ws/src/amr_bringup/config/factory_stations.yaml` | logic | [ros2_ws__src__amr_bringup__config__factory_stations.yaml.md](algorithms/ros2_ws__src__amr_bringup__config__factory_stations.yaml.md) | yes |
| `ros2_ws/src/amr_bringup/config/nav2_params.yaml` | logic | [ros2_ws__src__amr_bringup__config__nav2_params.yaml.md](algorithms/ros2_ws__src__amr_bringup__config__nav2_params.yaml.md) | yes |
| `ros2_ws/src/amr_bringup/config/slam.yaml` | setup | [ros2_ws__src__amr_bringup__config__slam.yaml.md](algorithms/ros2_ws__src__amr_bringup__config__slam.yaml.md) | yes |
| `ros2_ws/src/amr_bringup/launch/localize.launch.py` | logic | [ros2_ws__src__amr_bringup__launch__localize.launch.py.md](algorithms/ros2_ws__src__amr_bringup__launch__localize.launch.py.md) | yes |
| `ros2_ws/src/amr_bringup/launch/nav.launch.py` | logic | [ros2_ws__src__amr_bringup__launch__nav.launch.py.md](algorithms/ros2_ws__src__amr_bringup__launch__nav.launch.py.md) | yes |
| `ros2_ws/src/amr_bringup/launch/nav_layout.py` | logic | [ros2_ws__src__amr_bringup__launch__nav_layout.py.md](algorithms/ros2_ws__src__amr_bringup__launch__nav_layout.py.md) | yes |
| `ros2_ws/src/amr_bringup/launch/sim.launch.py` | logic | [ros2_ws__src__amr_bringup__launch__sim.launch.py.md](algorithms/ros2_ws__src__amr_bringup__launch__sim.launch.py.md) | yes |
| `ros2_ws/src/amr_bringup/launch/slam.launch.py` | logic | [ros2_ws__src__amr_bringup__launch__slam.launch.py.md](algorithms/ros2_ws__src__amr_bringup__launch__slam.launch.py.md) | yes |
| `ros2_ws/src/amr_bringup/launch/zone_geometry.py` | logic | [ros2_ws__src__amr_bringup__launch__zone_geometry.py.md](algorithms/ros2_ws__src__amr_bringup__launch__zone_geometry.py.md) | yes |
| `ros2_ws/src/amr_bringup/maps/keepout_mask.pgm` | setup | [setup-files.md](algorithms/setup-files.md) | - |
| `ros2_ws/src/amr_bringup/maps/keepout_mask.yaml` | logic | [ros2_ws__src__amr_bringup__maps__keepout_mask.yaml.md](algorithms/ros2_ws__src__amr_bringup__maps__keepout_mask.yaml.md) | yes |
| `ros2_ws/src/amr_bringup/maps/make_filter_masks.py` | logic | [ros2_ws__src__amr_bringup__maps__make_filter_masks.py.md](algorithms/ros2_ws__src__amr_bringup__maps__make_filter_masks.py.md) | yes |
| `ros2_ws/src/amr_bringup/maps/speed_mask.pgm` | setup | [setup-files.md](algorithms/setup-files.md) | - |
| `ros2_ws/src/amr_bringup/maps/speed_mask.yaml` | logic | [ros2_ws__src__amr_bringup__maps__speed_mask.yaml.md](algorithms/ros2_ws__src__amr_bringup__maps__speed_mask.yaml.md) | yes |
| `ros2_ws/src/amr_bringup/maps/warehouse.pgm` | setup | [setup-files.md](algorithms/setup-files.md) | - |
| `ros2_ws/src/amr_bringup/maps/warehouse.yaml` | setup | [ros2_ws__src__amr_bringup__maps__warehouse.yaml.md](algorithms/ros2_ws__src__amr_bringup__maps__warehouse.yaml.md) | yes |
| `ros2_ws/src/amr_bringup/models/amr/model.sdf` | logic | [ros2_ws__src__amr_bringup__models__amr__model.sdf.md](algorithms/ros2_ws__src__amr_bringup__models__amr__model.sdf.md) | yes |
| `ros2_ws/src/amr_bringup/package.xml` | setup | [ros2_ws__src__amr_bringup__package.xml.md](algorithms/ros2_ws__src__amr_bringup__package.xml.md) | yes |
| `ros2_ws/src/amr_bringup/worlds/factory.sdf` | logic | [ros2_ws__src__amr_bringup__worlds__factory.sdf.md](algorithms/ros2_ws__src__amr_bringup__worlds__factory.sdf.md) | yes |
| `ros2_ws/src/amr_bringup/worlds/warehouse.sdf` | logic | [ros2_ws__src__amr_bringup__worlds__warehouse.sdf.md](algorithms/ros2_ws__src__amr_bringup__worlds__warehouse.sdf.md) | yes |
| `ros2_ws/src/amr_mission/amr_mission/__init__.py` | logic | [ros2_ws__src__amr_mission__amr_mission____init__.py.md](algorithms/ros2_ws__src__amr_mission__amr_mission____init__.py.md) | yes |
| `ros2_ws/src/amr_mission/amr_mission/mission.py` | logic | [ros2_ws__src__amr_mission__amr_mission__mission.py.md](algorithms/ros2_ws__src__amr_mission__amr_mission__mission.py.md) | yes |
| `ros2_ws/src/amr_mission/amr_mission/mission_logic.py` | logic | [ros2_ws__src__amr_mission__amr_mission__mission_logic.py.md](algorithms/ros2_ws__src__amr_mission__amr_mission__mission_logic.py.md) | yes |
| `ros2_ws/src/amr_mission/config/mission.yaml` | logic | [ros2_ws__src__amr_mission__config__mission.yaml.md](algorithms/ros2_ws__src__amr_mission__config__mission.yaml.md) | yes |
| `ros2_ws/src/amr_mission/config/mission_factory.yaml` | logic | [ros2_ws__src__amr_mission__config__mission_factory.yaml.md](algorithms/ros2_ws__src__amr_mission__config__mission_factory.yaml.md) | yes |
| `ros2_ws/src/amr_mission/package.xml` | setup | [ros2_ws__src__amr_mission__package.xml.md](algorithms/ros2_ws__src__amr_mission__package.xml.md) | yes |
| `ros2_ws/src/amr_mission/resource/amr_mission` | setup | [setup-files.md](algorithms/setup-files.md) | - |
| `ros2_ws/src/amr_mission/setup.cfg` | setup | [ros2_ws__src__amr_mission__setup.cfg.md](algorithms/ros2_ws__src__amr_mission__setup.cfg.md) | yes |
| `ros2_ws/src/amr_mission/setup.py` | setup | [ros2_ws__src__amr_mission__setup.py.md](algorithms/ros2_ws__src__amr_mission__setup.py.md) | yes |
| `ros2_ws/src/amr_mission/test/test_mission_logic.py` | logic | [ros2_ws__src__amr_mission__test__test_mission_logic.py.md](algorithms/ros2_ws__src__amr_mission__test__test_mission_logic.py.md) | yes |
| `ros2_ws/src/amr_tests/CMakeLists.txt` | setup | [setup-files.md](algorithms/setup-files.md) | - |
| `ros2_ws/src/amr_tests/package.xml` | setup | [ros2_ws__src__amr_tests__package.xml.md](algorithms/ros2_ws__src__amr_tests__package.xml.md) | yes |
| `ros2_ws/src/amr_tests/test_docking.py` | logic | [ros2_ws__src__amr_tests__test_docking.py.md](algorithms/ros2_ws__src__amr_tests__test_docking.py.md) | yes |
| `ros2_ws/src/amr_tests/test_nav_config.py` | logic | [ros2_ws__src__amr_tests__test_nav_config.py.md](algorithms/ros2_ws__src__amr_tests__test_nav_config.py.md) | yes |
| `ros2_ws/src/amr_tests/test_navigation.py` | logic | [ros2_ws__src__amr_tests__test_navigation.py.md](algorithms/ros2_ws__src__amr_tests__test_navigation.py.md) | yes |
| `ros2_ws/src/amr_vda5050/amr_vda5050/__init__.py` | logic | [ros2_ws__src__amr_vda5050__amr_vda5050____init__.py.md](algorithms/ros2_ws__src__amr_vda5050__amr_vda5050____init__.py.md) | yes |
| `ros2_ws/src/amr_vda5050/amr_vda5050/bridge.py` | logic | [ros2_ws__src__amr_vda5050__amr_vda5050__bridge.py.md](algorithms/ros2_ws__src__amr_vda5050__amr_vda5050__bridge.py.md) | yes |
| `ros2_ws/src/amr_vda5050/amr_vda5050/config.py` | logic | [ros2_ws__src__amr_vda5050__amr_vda5050__config.py.md](algorithms/ros2_ws__src__amr_vda5050__amr_vda5050__config.py.md) | yes |
| `ros2_ws/src/amr_vda5050/amr_vda5050/messages.py` | logic | [ros2_ws__src__amr_vda5050__amr_vda5050__messages.py.md](algorithms/ros2_ws__src__amr_vda5050__amr_vda5050__messages.py.md) | yes |
| `ros2_ws/src/amr_vda5050/amr_vda5050/mqtt_link.py` | logic | [ros2_ws__src__amr_vda5050__amr_vda5050__mqtt_link.py.md](algorithms/ros2_ws__src__amr_vda5050__amr_vda5050__mqtt_link.py.md) | yes |
| `ros2_ws/src/amr_vda5050/amr_vda5050/ros_node.py` | logic | [ros2_ws__src__amr_vda5050__amr_vda5050__ros_node.py.md](algorithms/ros2_ws__src__amr_vda5050__amr_vda5050__ros_node.py.md) | yes |
| `ros2_ws/src/amr_vda5050/package.xml` | setup | [ros2_ws__src__amr_vda5050__package.xml.md](algorithms/ros2_ws__src__amr_vda5050__package.xml.md) | yes |
| `ros2_ws/src/amr_vda5050/resource/amr_vda5050` | setup | [setup-files.md](algorithms/setup-files.md) | - |
| `ros2_ws/src/amr_vda5050/setup.cfg` | setup | [ros2_ws__src__amr_vda5050__setup.cfg.md](algorithms/ros2_ws__src__amr_vda5050__setup.cfg.md) | yes |
| `ros2_ws/src/amr_vda5050/setup.py` | setup | [ros2_ws__src__amr_vda5050__setup.py.md](algorithms/ros2_ws__src__amr_vda5050__setup.py.md) | yes |
| `tests/test_broker_env.py` | logic | [tests__test_broker_env.py.md](algorithms/tests__test_broker_env.py.md) | yes |
| `tests/test_business_case.py` | logic | [tests__test_business_case.py.md](algorithms/tests__test_business_case.py.md) | yes |
| `tests/test_demo_scripts.py` | logic | [tests__test_demo_scripts.py.md](algorithms/tests__test_demo_scripts.py.md) | yes |
| `tests/test_factory_quote.py` | logic | [tests__test_factory_quote.py.md](algorithms/tests__test_factory_quote.py.md) | yes |
| `tests/test_robustness_seeded.py` | logic | [tests__test_robustness_seeded.py.md](algorithms/tests__test_robustness_seeded.py.md) | yes |
| `tests/test_factory_stations.py` | logic | [tests__test_factory_stations.py.md](algorithms/tests__test_factory_stations.py.md) | yes |
| `tests/test_launch_clock.py` | logic | [tests__test_launch_clock.py.md](algorithms/tests__test_launch_clock.py.md) | yes |
| `tests/test_mqtt_goodbye.py` | logic | [tests__test_mqtt_goodbye.py.md](algorithms/tests__test_mqtt_goodbye.py.md) | yes |
| `tests/test_radish_to_bag.py` | logic | [tests__test_radish_to_bag.py.md](algorithms/tests__test_radish_to_bag.py.md) | yes |
| `tests/test_ship_draft_commands.py` | logic | [tests__test_ship_draft_commands.py.md](algorithms/tests__test_ship_draft_commands.py.md) | yes |
| `tests/test_vda5050_e2e.py` | logic | [tests__test_vda5050_e2e.py.md](algorithms/tests__test_vda5050_e2e.py.md) | yes |
| `tools/business_case.py` | logic | [tools__business_case.py.md](algorithms/tools__business_case.py.md) | yes |
| `tools/check_sim_files.py` | logic | [tools__check_sim_files.py.md](algorithms/tools__check_sim_files.py.md) | yes |
| `tools/demo.sh` | logic | [tools__demo.sh.md](algorithms/tools__demo.sh.md) | yes |
| `tools/factory_quote.py` | logic | [tools__factory_quote.py.md](algorithms/tools__factory_quote.py.md) | yes |
| `tools/map_drive.py` | logic | [tools__map_drive.py.md](algorithms/tools__map_drive.py.md) | yes |
| `tools/radish_to_bag.py` | logic | [tools__radish_to_bag.py.md](algorithms/tools__radish_to_bag.py.md) | yes |
| `tools/record_demo_video.sh` | logic | [tools__record_demo_video.sh.md](algorithms/tools__record_demo_video.sh.md) | yes |

## The copied projects inside this branch

`projects/p10-amr-quote/` and `projects/p06x-charger-planner/` were copied into this branch for the factory quote (`tools/factory_quote.py` imports both). Their cards live in each copy's own `learn/algorithms/` folder; the coverage checker does not scan them, so this table was made by hand on 2026-11-29 (Q14) with `git ls-files`.

| Copy | Tracked files outside `learn/` | Own card | Shared card `learn/algorithms/setup-files.md` |
|---|---|---|---|
| p10-amr-quote | 26 | 19 (every code, contract, example, test and world file) | 7: README, SPEC, BUILD_REPORT, PC_CHECKS, requirements.txt, demo/demo_script.md, demo/run_demo.sh |
| p06x-charger-planner | 18 | 12 (every code, contract, config and test file, including `test_review_fixes.py` from Q12) | 6: README, SPEC, BUILD_REPORT, requirements.txt, .gitignore, demo/run_demo.sh |

The copies now differ from their own branches (`build/p10-amr-quote`, `build/p06x-charger-planner`) by the Q12 CodeRabbit fixes; see `NIGHT-REVIEW.md`.

