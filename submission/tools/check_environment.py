"""Read-only preflight for the TA command; does not start/reset the simulator."""
import json
import os
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'part2'))
from ament_index_python.packages import get_package_share_directory
import rclpy
import gymnasium
import numpy
import torch
from agent import Agent


def main():
    root=Path(__file__).resolve().parents[1]
    world=Path(get_package_share_directory('gazebo_ros'))/'worlds/empty.world'
    fallback=Path('/usr/share/gazebo-11/worlds/empty.world')
    model=root/'part2/models/ddqn_seed3303_step300000.pth'
    agent=Agent.load(model)
    print(json.dumps(dict(python=sys.version,ros_distro=os.getenv('ROS_DISTRO'),
         torch=torch.__version__,numpy=numpy.__version__,gymnasium=gymnasium.__version__,
         handout_world_exists=world.is_file(),gazebo_empty_world_exists=fallback.is_file(),
         model_loaded=True,model_training_seed=agent.seed,model_steps=agent.steps,
         model_actions=81,model_observation_size=16),indent=2))


if __name__=='__main__':
    main()
