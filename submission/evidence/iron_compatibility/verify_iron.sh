#!/usr/bin/env bash
# Inside the rootless Iron compatibility container; /work is a dedicated host folder.
set -eo pipefail
source /opt/ros/iron/setup.bash
export ROS_DOMAIN_ID=190
export ROS_LOCALHOST_ONLY=1
export GAZEBO_MASTER_URI=http://127.0.0.1:11690
export GAZEBO_MODEL_DATABASE_URI=""
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MPLBACKEND=Agg
mkdir -p /work/ws/src /work/results
# Iron final Debian packages omit gazebo_ros/worlds. Materialize the handout's
# path using Gazebo Classic's own obstacle-free world (sun + ground plane).
if [ ! -f /opt/ros/iron/share/gazebo_ros/worlds/empty.world ]; then
  mkdir -p /opt/ros/iron/share/gazebo_ros/worlds
  ln -s /usr/share/gazebo-11/worlds/empty.world /opt/ros/iron/share/gazebo_ros/worlds/empty.world
fi
test -f /opt/ros/iron/share/gazebo_ros/worlds/empty.world
for package in nsysu_drone_description nsysu_drone_bringup nsysu_drone_control; do
  ln -sfn /starter/$package /work/ws/src/$package
done
cd /work/ws
colcon build --symlink-install --parallel-workers 3 --cmake-args \
  -DBUILD_TESTING=OFF -DCMAKE_BUILD_TYPE=Release > /work/results/build.log 2>&1
source install/setup.bash
export GAZEBO_MODEL_PATH="/usr/share/gazebo-11/models:${GAZEBO_MODEL_PATH:-}"
export GAZEBO_RESOURCE_PATH="/usr/share/gazebo-11:${GAZEBO_RESOURCE_PATH:-}"
cd /submission/part2
python3 -m unittest -v test_core > /work/results/unit-tests.log 2>&1
python3 -m pip freeze > /work/results/pip-freeze.txt
dpkg-query -W 'ros-iron-*' 'gazebo*' > /work/results/ros-gazebo-versions.txt
python3 - <<'PY' > /work/results/environment.json
import sys,torch,numpy,gymnasium,json
print(json.dumps(dict(python=sys.version,torch=torch.__version__,numpy=numpy.__version__,
                     gymnasium=gymnasium.__version__,ros='iron',device='cpu'),indent=2))
PY
ros2 launch nsysu_drone_bringup nsysu_drone_gazebo.launch.py use_gui:=false \
  world:=/opt/ros/iron/share/gazebo_ros/worlds/empty.world \
  > /work/results/simulator.log 2>&1 &
HW2_IRON_SIM_PID=$!
trap 'kill -INT "$HW2_IRON_SIM_PID" 2>/dev/null || true' EXIT
cd /submission
python3 test.py --model /work/selected_model.pth --episodes 100 --seed 90001 \
  --output /work/results/evaluation_100 --trace-episodes -1 \
  > /work/results/evaluation.log 2>&1
python3 test.py --model /work/selected_model.pth --episodes 2 --seed 17 \
  --output /work/results/seed_17_smoke --trace-episodes -1 \
  > /work/results/seed-17.log 2>&1
cat /work/results/evaluation_100/summary.json
