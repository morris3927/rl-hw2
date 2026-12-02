"""Reconstruct the frozen policy's action for the reported failure, without ROS."""
import json
from pathlib import Path
import sys
import numpy as np
import torch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'part2'))
from agent import Agent
from task import ACTIONS,observe,heading_rotation,euler


def main():
    torch.set_num_threads(1)
    rows=[json.loads(line) for line in
          (ROOT/'part2/logs/final_primary/trajectories/episode_070.jsonl').read_text().splitlines()]
    first=rows[1]
    observation=observe(np.array(first['position']),first['quaternion'],
                        np.array(first['body_velocity']),np.array(first['angular_velocity']),
                        np.array(first['goal']),np.array(first['command']),first['step'])
    agent=Agent.load(ROOT/'part2/models/ddqn_seed3303_step300000.pth')
    with torch.no_grad():
        q=agent.online(torch.tensor(observation).unsqueeze(0))[0].numpy()
    action=int(q.argmax())
    yaw=euler(first['quaternion'])[2]
    error=heading_rotation(yaw) @ (np.array(first['goal'][:3])-first['position'])
    print(json.dumps(dict(episode=70,recorded_action=rows[2]['action'],
          reconstructed_action=action,command=ACTIONS[action].tolist(),
          commanded_radial_closing_speed_mps=float(np.dot(ACTIONS[action,:3],error)/np.linalg.norm(error)),
          selected_q=float(q[action]),realized_discounted_future_return=sum(
              .99**i*step['reward'] for i,step in enumerate(rows[2:])),
          caveat='One realized rollout is not a statistical Q-bias estimate'),indent=2))


if __name__=='__main__':
    main()
