#!/usr/bin/env bash
# Source this file on the remote host before using the native ROS environment.
# An instance owns a separate ROS domain and Gazebo master, including reset_world.
set -e
HW2_REMOTE_ROOT="${HW2_REMOTE_ROOT:-$HOME/rl_hw2}"
source /opt/miniconda3/etc/profile.d/conda.sh
conda activate "$HW2_REMOTE_ROOT/env"
source "$HW2_REMOTE_ROOT/ws/install/setup.bash"
HW2_INSTANCE="${HW2_INSTANCE:-0}"
export ROS_DOMAIN_ID="$((80 + HW2_INSTANCE))"
export ROS_LOCALHOST_ONLY=1
export GAZEBO_MASTER_URI="http://127.0.0.1:$((11450 + HW2_INSTANCE))"
export GAZEBO_MODEL_DATABASE_URI=""
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1

