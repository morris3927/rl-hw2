"""Asynchronous collectors + one Double DQN learner, with real ROS/Gazebo steps."""
import argparse
import csv
from dataclasses import asdict
import json
import multiprocessing as mp
from multiprocessing.connection import wait
import os
os.environ.setdefault('CUBLAS_WORKSPACE_CONFIG',':4096:8')
from pathlib import Path
import platform
import time
import numpy as np
import torch
from agent import Agent, Config
from worker import worker


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    # steps 是包含已訓練步數的累積目標；resume 到 100k 不是再新增 100k。
    parser.add_argument('--steps', type=int, default=20_000, help='Total transitions, including resumed steps')
    parser.add_argument('--envs', type=int, default=8)
    parser.add_argument('--domain-start', type=int, default=80)
    parser.add_argument('--seed', type=int, default=1101)
    parser.add_argument('--device', default='cpu')
    parser.add_argument('--checkpoint-every', type=int, default=5_000)
    parser.add_argument('--epsilon-steps', type=int, default=60_000)
    parser.add_argument('--algorithm', choices=['double','dqn'], default='double')
    parser.add_argument('--reward-version', default='safe', choices=['safe','unsafe_no_failure_cost'])
    parser.add_argument('--resume', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    agent = Agent.load(args.resume, device=args.device, resume=True) if args.resume else Agent(
        Config(epsilon_steps=args.epsilon_steps, double_dqn=args.algorithm == 'double'),
        seed=args.seed, device=args.device)
    if args.resume and (agent.seed != args.seed or agent.config.double_dqn != (args.algorithm == 'double')):
        raise ValueError('Resume seed/algorithm differs from the original run')
    config = dict(vars(args), agent=asdict(agent.config), python=platform.python_version(),
                  torch=torch.__version__, numpy=np.__version__,
                  cuda_available=torch.cuda.is_available(), note='Resuming does not restore simulator states')
    (args.output/'config.json').write_text(json.dumps(config, default=str, indent=2)+'\n')
    (args.output/'models').mkdir()
    # 每個 worker 接一個已由外部啟動的獨立模擬器；主程序統一做神經網路更新。
    ctx = mp.get_context('spawn')
    processes, connections, states, pending = [], [], {}, {}
    # 由 training seed、已收集步數衍生各 worker 的亂數，避免平行環境抽到同一串目標。
    seeds = [int(s.generate_state(1)[0]) for s in
             np.random.SeedSequence([args.seed,agent.steps]).spawn(args.envs)]
    stats = {i: {'reward': 0.0, 'length': 0, 'episode': 0} for i in range(args.envs)}
    episode_rows, update_rows = [], []
    started = time.monotonic()
    last_checkpoint = agent.steps
    loss_window = []
    traces = {}
    (args.output/'traces').mkdir()
    initial_steps = agent.steps
    try:
        for i in range(args.envs):
            parent, child = ctx.Pipe()
            process = ctx.Process(target=worker, args=(child, args.domain_start+i, seeds[i],
                                                       args.reward_version))
            process.start()
            child.close()
            connections.append(parent)
            processes.append(process)
            pending[parent] = (i, 'reset')
            parent.send(('reset', None))
        with (args.output/'episodes.csv').open('w', newline='') as episode_file, \
             (args.output/'updates.csv').open('w', newline='') as update_file:
            episode_writer = update_writer = None
            while agent.steps < args.steps:
                ready = wait(connections, timeout=90)
                if not ready:
                    raise TimeoutError('No collector response in 90 seconds')
                actionable = []
                for connection in ready:
                    i, kind = pending[connection]
                    status, result = connection.recv()
                    if status != 'ok':
                        raise RuntimeError(f'Collector {i}: {result}')
                    if kind == 'reset':
                        observation, reset_info = result
                        if stats[i]['episode'] < 3 or stats[i]['episode'] % 50 == 0:
                            trace = (args.output/'traces'/f'actor_{i}_episode_{stats[i]["episode"]}.jsonl').open('w')
                            trace.write(json.dumps({'reset':reset_info})+'\n')
                            traces[i] = trace
                        states[i] = observation
                        actionable.append((connection, i))
                    else:
                        observation, value, terminated, truncated, info = result
                        old_observation, action = states[i]
                        # The 300-step horizon is part of the MDP and time is observed.
                        # 存一筆 transition，再依設定頻率學習；每四筆資料約更新一次。
                        agent.add(old_observation, action, value, observation, terminated or truncated)
                        update = agent.learn()
                        if update is not None:
                            loss_window.append(update)
                        stats[i]['reward'] += value
                        stats[i]['length'] += 1
                        if i in traces:
                            traces[i].write(json.dumps(dict(info, action=action, reward=value))+'\n')
                        if terminated or truncated:
                            if i in traces:
                                traces.pop(i).close()
                            row = dict(step=agent.steps, actor=i, episode=stats[i]['episode'],
                                       episode_reward=stats[i]['reward'], length=stats[i]['length'],
                                       success=info['success'], failure=info['failure'],
                                       final_distance=info['distance'], heading_error=info['heading_error'],
                                       epsilon=agent.epsilon, elapsed_seconds=time.monotonic()-started)
                            episode_rows.append(row)
                            if episode_writer is None:
                                episode_writer = csv.DictWriter(episode_file, fieldnames=list(row))
                                episode_writer.writeheader()
                            episode_writer.writerow(row)
                            episode_file.flush()
                            stats[i] = {'reward': 0.0, 'length': 0, 'episode': stats[i]['episode']+1}
                            connection.send(('reset', None))
                            pending[connection] = (i, 'reset')
                        else:
                            states[i] = observation
                            actionable.append((connection, i))
                if actionable:
                    actions = agent.act([states[i] for _, i in actionable])
                    for (connection, i), action in zip(actionable, actions):
                        states[i] = (states[i], int(action))
                        connection.send(('step', int(action)))
                        pending[connection] = (i, 'step')
                # 定期保存推論權重、可接續 checkpoint 和曲線資料，避免長時間實驗中斷後全失。
                if agent.steps-last_checkpoint >= args.checkpoint_every:
                    elapsed = time.monotonic()-started
                    row = dict(step=agent.steps, elapsed_seconds=elapsed,
                               transitions_per_second=(agent.steps-initial_steps)/elapsed,
                               epsilon=agent.epsilon, episodes=len(episode_rows),
                               recent_success_rate=float(np.mean([r['success'] for r in episode_rows[-50:]]))
                               if episode_rows else 0.0,
                               recent_reward=float(np.mean([r['episode_reward'] for r in episode_rows[-50:]]))
                               if episode_rows else 0.0,
                               loss=float(np.mean([r['loss'] for r in loss_window])) if loss_window else 0.0,
                               mean_q=float(np.mean([r['mean_q'] for r in loss_window])) if loss_window else 0.0)
                    update_rows.append(row)
                    if update_writer is None:
                        update_writer = csv.DictWriter(update_file, fieldnames=list(row))
                        update_writer.writeheader()
                    update_writer.writerow(row)
                    update_file.flush()
                    extra = dict(reward_version=args.reward_version, observation='heading_relative_v1',
                                 collector_seeds=seeds)
                    agent.save(args.output/'models'/f'ddqn_step_{agent.steps}.pth', extra=extra)
                    agent.save(args.output/'models'/'resume.pth', resume=True, extra=extra)
                    last_checkpoint = agent.steps
                    loss_window.clear()
                    print(json.dumps(row), flush=True)
            agent.save(args.output/'models'/'final.pth', extra={'reward_version':args.reward_version})
            agent.save(args.output/'models'/'resume.pth', resume=True,
                       extra={'reward_version':args.reward_version})
            print(json.dumps({'finished_steps': agent.steps, 'episodes': len(episode_rows),
                              'wall_seconds':time.monotonic()-started}), flush=True)
    finally:
        for trace in traces.values():
            trace.close()
        # Each worker may still be completing a step/reset. Ask it to stop, allow
        # its zero command to be sent, then terminate only our own stuck processes.
        for connection in connections:
            try:
                connection.send(('close', None))
            except (OSError, BrokenPipeError):
                pass
        for process in processes:
            process.join(timeout=15)
            if process.is_alive():
                process.terminate()
                process.join(timeout=5)
        for connection in connections:
            connection.close()


if __name__ == '__main__':
    main()
