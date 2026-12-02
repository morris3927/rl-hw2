#!/usr/bin/env bash
# Usage: HW2_INSTANCE=0 bash launch_native.sh
set -e
source "$(dirname "${BASH_SOURCE[0]}")/native_runtime.sh"
exec ros2 launch nsysu_drone_bringup nsysu_drone_gazebo.launch.py \
  use_gui:=false world:="$CONDA_PREFIX/share/gazebo_ros/worlds/empty.world"

