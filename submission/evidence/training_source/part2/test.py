"""Greedy Task A evaluation; ROS/Gazebo must already be running externally."""
import argparse
import csv
import json
import random
from pathlib import Path
import numpy as np
import torch
from agent import Agent
from drone_env import DroneEnv
from task import ACTIONS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', type=Path)
    parser.add_argument('--controller', choices=['model','discrete_pd'], default='model')
    parser.add_argument('--episodes', type=int, default=100)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--trace-episodes', type=int, default=3)
    parser.add_argument('--indices', type=int, nargs='+', help='Evaluate these indices of the seed-derived goals')
    args = parser.parse_args()
    if args.episodes < 1 or (args.controller == 'model' and args.model is None):
        parser.error('Positive episodes and a model path are required for model evaluation')
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    agent = Agent.load(args.model) if args.controller == 'model' else None
    # Loading weights initializes a temporary network; reset all RNGs afterward.
    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    if agent:
        agent.rng = np.random.default_rng(args.seed)
    if args.output:
        args.output.mkdir(parents=True, exist_ok=False)
    env = DroneEnv()
    rows = []
    from task import sample_goal
    indices = args.indices if args.indices is not None else list(range(args.episodes))
    rng = np.random.default_rng(args.seed)
    goals = [sample_goal(rng) for _ in range(max(indices)+1)]
    try:
        for episode in indices:
            obs, reset = env.reset(seed=args.seed+episode, options={'goal':goals[episode]})
            total = 0.0
            trace = None
            if args.output and (args.trace_episodes < 0 or episode < args.trace_episodes):
                trace = (args.output/f'episode_{episode:03d}.jsonl').open('w')
                trace.write(json.dumps({'reset':reset})+'\n')
            try:
                while True:
                    if agent:
                        action = int(agent.act([obs], explore=False)[0])
                    else:
                        error = obs[:3]*np.array([5,5,3])
                        velocity = obs[3:6]*2
                        yaw_error = np.arctan2(obs[6], obs[7])
                        command = np.r_[1.5*error-0.6*velocity, 2.5*yaw_error-0.3*obs[8]*2]
                        # A separate diagnostic controller, never labelled as RL.
                        action = int(np.square(ACTIONS-command).sum(1).argmin())
                    obs, value, terminated, truncated, info = env.step(action)
                    total += value
                    if trace:
                        trace.write(json.dumps(dict(info, action=action, reward=value))+'\n')
                    if terminated or truncated:
                        break
            finally:
                if trace:
                    trace.close()
            rows.append({'episode':episode, 'reward':total, 'success':info['success'],
                         'steps':info['step'], 'failure':info['failure'],
                         'final_distance':info['distance'], 'heading_error':info['heading_error'],
                         'goal':json.dumps(reset['goal'])})
            if args.output:
                with (args.output/'episodes.csv').open('w', newline='') as file:
                    writer = csv.DictWriter(file, fieldnames=list(rows[0]))
                    writer.writeheader()
                    writer.writerows(rows)
            result = {'episodes':len(rows), 'seed':args.seed, 'controller':args.controller,
                      'success_rate':float(np.mean([r['success'] for r in rows])),
                      'mean_episode_reward':float(np.mean([r['reward'] for r in rows]))}
            if args.output:
                (args.output/'summary.json').write_text(json.dumps(result, indent=2)+'\n')
            print(json.dumps(dict(rows[-1], running_success_rate=result['success_rate'])), flush=True)
        print(json.dumps(result), flush=True)
    finally:
        env.close()


if __name__ == '__main__':
    main()
