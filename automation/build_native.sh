#!/usr/bin/env bash
# Build the upstream source inside an already-created native Conda environment.
set -e
HW2_REMOTE_ROOT="${HW2_REMOTE_ROOT:-$HOME/rl_hw2}"
source /opt/miniconda3/etc/profile.d/conda.sh
conda activate "$HW2_REMOTE_ROOT/env"
mkdir -p "$HW2_REMOTE_ROOT/ws/src"
for package in nsysu_drone_description nsysu_drone_bringup nsysu_drone_control; do
  ln -sfn "$HW2_REMOTE_ROOT/starter/$package" "$HW2_REMOTE_ROOT/ws/src/$package"
done
cd "$HW2_REMOTE_ROOT/ws"
colcon build --symlink-install --parallel-workers 3 --cmake-args \
  -DBUILD_TESTING=OFF -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5

