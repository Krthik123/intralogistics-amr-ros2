# POC2 commands. Run from projects/poc2-intralogistics-amr/.
# Every target runs the ROS stack inside the Docker image; the PC needs only Docker and an X11 session.
COMPOSE := docker compose -f ../poc-shared/docker-compose.yml
ROS_SETUP := source /opt/ros/jazzy/setup.bash
# make demo isolation: override on the command line for a second demo, e.g. make demo ROS_DOMAIN_ID=43 GZ_PARTITION=poc2-b
ROS_DOMAIN_ID ?= 42
GZ_PARTITION ?= poc2-demo
DEMO_ENV := ROS_DOMAIN_ID=$(ROS_DOMAIN_ID) GZ_PARTITION=$(GZ_PARTITION)
BUILD := colcon build --symlink-install

.PHONY: help build check build-ws sim slam localize test quote demo demo-dry-run demo-video xhost-off clean

help:
	@echo "make build      build the Docker image (about 20-30 min the first time)"
	@echo "make check      static checks (no Docker, no ROS needed)"
	@echo "make build-ws   colcon build of ros2_ws inside the container"
	@echo "make sim        Gazebo warehouse with the AMR (needs X11; run make xhost-off afterwards)"
	@echo "make slam       drive with teleop while slam_toolbox maps (run sim in another terminal)"
	@echo "make localize   AMCL and EKF on the saved map (maps/warehouse.yaml)"
	@echo "make test       colcon test for amr_bringup"
	@echo "make quote      factory quote page (robots, chargers, rupees): quote/factory-quote.md, plain Python"
	@echo "make demo       NOT RUN YET: sim + localization + Nav2 + VDA 5050 bridge + dashboard, isolated by ROS_DOMAIN_ID and GZ_PARTITION"
	@echo "make demo-dry-run  print the demo commands in order, start nothing"
	@echo "make demo-video NOT RUN YET: run the demo and record a 3.5 min screen video"
	@echo "make xhost-off  close the X11 access opened by make sim"
	@echo "make clean      remove colcon build, install and log folders"

build:
	$(COMPOSE) build amr

check:
	python3 tools/check_sim_files.py
	python3 ../poc-shared/tools/check_stack_files.py
	python3 -m py_compile ros2_ws/src/amr_bringup/launch/sim.launch.py \
		ros2_ws/src/amr_bringup/launch/slam.launch.py \
		ros2_ws/src/amr_bringup/launch/localize.launch.py
	xmllint --noout ros2_ws/src/amr_bringup/models/amr/model.sdf ros2_ws/src/amr_bringup/worlds/warehouse.sdf

build-ws:
	$(COMPOSE) run --rm amr bash -c "cd /ros2_ws && $(ROS_SETUP) && $(BUILD)"

xhost:
	xhost +local:docker

xhost-off:
	xhost -local:docker

sim: xhost build-ws
	$(COMPOSE) run --rm amr bash -c "cd /ros2_ws && $(ROS_SETUP) && source install/setup.bash && ros2 launch amr_bringup sim.launch.py"

slam: xhost
	$(COMPOSE) run --rm amr bash -c "cd /ros2_ws && $(ROS_SETUP) && source install/setup.bash && ros2 launch amr_bringup slam.launch.py"

localize: xhost
	$(COMPOSE) run --rm amr bash -c "cd /ros2_ws && $(ROS_SETUP) && source install/setup.bash && ros2 launch amr_bringup localize.launch.py"

test:
	$(COMPOSE) run --rm amr bash -c "cd /ros2_ws && $(ROS_SETUP) && $(BUILD) --packages-select amr_bringup && colcon test --packages-select amr_bringup && colcon test-result --verbose"

quote:
	python3 tools/factory_quote.py

demo:
	$(DEMO_ENV) bash tools/demo.sh

demo-dry-run:
	$(DEMO_ENV) bash tools/demo.sh --dry-run

demo-video:
	$(DEMO_ENV) bash tools/record_demo_video.sh

clean:
	rm -rf ros2_ws/build ros2_ws/install ros2_ws/log
