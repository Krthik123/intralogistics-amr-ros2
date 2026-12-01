# POC2 commands. Run from projects/poc2-intralogistics-amr/.
# Every target runs the ROS stack inside the Docker image; the PC needs only Docker and an X11 session.
COMPOSE := docker compose -f ../poc-shared/docker-compose.yml
ROS_SETUP := source /opt/ros/jazzy/setup.bash
# Isolation for EVERY ROS/Gazebo target (sim, slam, localize, test, build-ws, demo): one shared default, so
# `make sim` in one terminal and `make localize` in another still talk to each other, while a run with other
# values (e.g. make sim ROS_DOMAIN_ID=43 GZ_PARTITION=poc2-b) or with nothing set (domain 0) is kept apart.
ROS_DOMAIN_ID ?= 42
GZ_PARTITION ?= poc2-demo
DEMO_ENV := ROS_DOMAIN_ID=$(ROS_DOMAIN_ID) GZ_PARTITION=$(GZ_PARTITION)
ISOLATE := -e ROS_DOMAIN_ID=$(ROS_DOMAIN_ID) -e GZ_PARTITION=$(GZ_PARTITION)
RUN := $(COMPOSE) run --rm $(ISOLATE) amr
BUILD := colcon build --symlink-install

.PHONY: help ids build check build-ws sim slam localize test quote demo demo-dry-run demo-video xhost-off clean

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
	@echo "ROS targets use ROS_DOMAIN_ID=$(ROS_DOMAIN_ID) GZ_PARTITION=$(GZ_PARTITION); override both on the command line"

# Refuse IDs the ROS 2 docs do not allow (0-101) and partitions that would break a container name.
ids:
	@echo "$(ROS_DOMAIN_ID)" | grep -Eqx '[0-9]+' && [ "$(ROS_DOMAIN_ID)" -le 101 ] \
		|| { echo "ROS_DOMAIN_ID must be a whole number from 0 to 101, got '$(ROS_DOMAIN_ID)'" >&2; exit 2; }
	@echo "$(GZ_PARTITION)" | grep -Eqx '[A-Za-z0-9_-]+' \
		|| { echo "GZ_PARTITION must be letters, digits, '-' or '_', got '$(GZ_PARTITION)'" >&2; exit 2; }

build:
	$(COMPOSE) build amr

check:
	python3 tools/check_sim_files.py
	python3 ../poc-shared/tools/check_stack_files.py
	python3 -m py_compile ros2_ws/src/amr_bringup/launch/sim.launch.py \
		ros2_ws/src/amr_bringup/launch/slam.launch.py \
		ros2_ws/src/amr_bringup/launch/localize.launch.py
	xmllint --noout ros2_ws/src/amr_bringup/models/amr/model.sdf ros2_ws/src/amr_bringup/worlds/warehouse.sdf ros2_ws/src/amr_bringup/worlds/factory.sdf

build-ws: ids
	$(RUN) bash -c "cd /ros2_ws && $(ROS_SETUP) && $(BUILD)"

xhost:
	xhost +local:docker

xhost-off:
	xhost -local:docker

# make sim WORLD=factory loads worlds/factory.sdf
WORLD ?= warehouse

sim: ids xhost build-ws
	$(RUN) bash -c "cd /ros2_ws && $(ROS_SETUP) && source install/setup.bash && ros2 launch amr_bringup sim.launch.py world:=$(WORLD)"

slam: ids xhost
	$(RUN) bash -c "cd /ros2_ws && $(ROS_SETUP) && source install/setup.bash && ros2 launch amr_bringup slam.launch.py"

localize: ids xhost
	$(RUN) bash -c "cd /ros2_ws && $(ROS_SETUP) && source install/setup.bash && ros2 launch amr_bringup localize.launch.py"

test: ids
	$(RUN) bash -c "cd /ros2_ws && $(ROS_SETUP) && $(BUILD) --packages-select amr_bringup && colcon test --packages-select amr_bringup && colcon test-result --verbose"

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
