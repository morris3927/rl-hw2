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


# 正式測試不學習、不探索；每一步可保存軌跡，供核對 reward 和成功判定。
def rollout(env, agent, observation, trace):
    total = 0.0
    while True:
        if agent:
            action = int(agent.act([observation], explore=False)[0])
        # 沒有 agent 的分支僅供明確指定的 discrete_pd 診斷對照，不是 RL 的備援。
        else:
            error = observation[:3]*np.array([5,5,3])
            velocity = observation[3:6]*2
            yaw_error = np.arctan2(observation[6], observation[7])
            command = np.r_[1.5*error-0.6*velocity,2.5*yaw_error-0.3*observation[8]*2]
            action = int(np.square(ACTIONS-command).sum(1).argmin())
        observation,value,terminated,truncated,info = env.step(action)
        total += value
        if trace:
            trace.write(json.dumps(dict(info,action=action,reward=value))+'\n')
        if terminated or truncated:
            return total,info


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', type=Path)
    parser.add_argument('--controller', choices=['model','discrete_pd'], default='model')
    parser.add_argument('--episodes', type=int, default=100)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--trace-episodes', type=int, default=3)
    parser.add_argument('--indices', type=int, nargs='+', help='Evaluate these indices of the seed-derived goals')
    parser.add_argument('--max-infrastructure-retries',type=int,default=2,
                        help='Retry only missing ROS observations/reset timeouts; never policy failures')
    args = parser.parse_args()
    if args.episodes < 1 or (args.controller == 'model' and args.model is None):
        parser.error('Positive episodes and a model path are required for model evaluation')
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    # CLI seed 固定我們自己的亂數；plugin 擾動未提供 seed 介面，重跑分數仍可能變動。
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
    from ros_bridge import DroneTransportError
    rows = []
    infrastructure_retries = 0
    from task import sample_goal
    indices = args.indices if args.indices is not None else list(range(args.episodes))
    if not indices or len(set(indices))!=len(indices) or min(indices)<0 or max(indices)>=args.episodes:
        parser.error('Episode indices must be unique and inside [0, episodes)')
    rng = np.random.default_rng(args.seed)
    # 先用同一個 base seed 抽完整目標序列，平行分派仍能測到對應局的相同目標。
    goals = [sample_goal(rng) for _ in range(max(indices)+1)]
    try:
        for episode in indices:
            # 只重試通訊／reset 問題，並沿用同一目標；真的越界或未達標仍直接記失敗。
            for attempt in range(args.max_infrastructure_retries+1):
                trace = None
                trace_path = None
                try:
                    obs,reset = env.reset(seed=args.seed+episode,options={'goal':goals[episode]})
                    if args.output and (args.trace_episodes<0 or episode<args.trace_episodes):
                        trace_path = args.output/f'episode_{episode:03d}.attempt_{attempt}.jsonl'
                        trace = trace_path.open('w')
                        trace.write(json.dumps({'reset':reset})+'\n')
                    total,info = rollout(env,agent,obs,trace)
                    if trace:
                        trace.close()
                        trace = None
                        trace_path.replace(args.output/f'episode_{episode:03d}.jsonl')
                    break
                except (DroneTransportError,TimeoutError) as error:
                    record = {'episode':episode,'attempt':attempt,'error':str(error),
                              'goal':goals[episode].tolist(),'kind':'infrastructure_error'}
                    print(json.dumps(record),flush=True)
                    if args.output:
                        with (args.output/'infrastructure_errors.jsonl').open('a') as file:
                            file.write(json.dumps(record)+'\n')
                    if attempt==args.max_infrastructure_retries:
                        raise
                    infrastructure_retries += 1
                finally:
                    if trace:
                        trace.close()
            rows.append({'episode':episode, 'reward':total, 'success':info['success'],
                         'steps':info['step'], 'failure':info['failure'],
                         'final_distance':info['distance'], 'heading_error':info['heading_error'],
                         'goal':json.dumps(reset['goal']),'infrastructure_retries':attempt})
            if args.output:
                with (args.output/'episodes.csv').open('w', newline='') as file:
                    writer = csv.DictWriter(file, fieldnames=list(rows[0]))
                    writer.writeheader()
                    writer.writerows(rows)
            result = {'episodes':len(rows), 'seed':args.seed, 'controller':args.controller,
                      'success_rate':float(np.mean([r['success'] for r in rows])),
                      'infrastructure_retry_count':infrastructure_retries,
                      'mean_episode_reward':float(np.mean([r['reward'] for r in rows]))}
            if args.output:
                (args.output/'summary.json').write_text(json.dumps(result, indent=2)+'\n')
            print(json.dumps(dict(rows[-1], running_success_rate=result['success_rate'])), flush=True)
        print(json.dumps(result), flush=True)
    finally:
        env.close()


if __name__ == '__main__':
    main()
