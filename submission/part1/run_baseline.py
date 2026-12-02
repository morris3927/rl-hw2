"""Run the starter P law, score both Part 1 and Task A, save every trajectory."""
import argparse
import csv
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'part2'))
import numpy as np
from drone_env import DroneEnv
from task import classical_command


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--episodes', type=int, default=20)
    parser.add_argument('--seed', type=int, default=40001)
    parser.add_argument('--kp', type=float, default=0.5)
    parser.add_argument('--max-speed', type=float, default=1.0)
    parser.add_argument('--goal', type=float, nargs=4, metavar=('X','Y','Z','YAW_DEG'))
    parser.add_argument('--indices', type=int, nargs='+', help='Indices in the seed-derived goal sequence')
    parser.add_argument('--controller', choices=['classical','audit_hover','audit_descend'], default='classical')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / 'config.json').write_text(json.dumps(vars(args), default=str, indent=2)+'\n')
    # 共用 RL 的 reset、計時與軌跡紀錄，但動作由原始 P 控制律產生。
    env = DroneEnv()
    rows = []
    from task import sample_goal
    indices = args.indices if args.indices is not None else list(range(args.episodes))
    rng = np.random.default_rng(args.seed)
    goals = [sample_goal(rng) for _ in range(max(indices)+1)]
    try:
        for episode in indices:
            options = {'goal': goals[episode]}
            if args.goal:
                goal = np.array(args.goal, dtype=np.float64)
                goal[3] = np.deg2rad(goal[3])
                options = {'goal': goal}
            obs, reset = env.reset(seed=args.seed+episode, options=options)
            total = unsafe_total = 0.0
            trace = args.output / f'episode_{episode:03d}.jsonl'
            with trace.open('w') as file:
                file.write(json.dumps({'reset': reset})+'\n')
                while True:
                    command = classical_command(env.bridge.snapshot()[0], env.goal,
                                                kp=args.kp, max_speed=args.max_speed)
                    if args.controller == 'audit_descend':
                        command = np.array([0,0,-0.6,0])
                    elif args.controller == 'audit_hover':
                        pos, _, vel, _ = env.bridge.snapshot()
                        command = np.array([0,0,np.clip(1.5*(1.5-pos[2])-0.5*vel[2],-0.6,0.6),0])
                    obs, value, terminated, truncated, info = env.step_command(command)
                    total += value
                    unsafe_total += value-info['reward_terms']['failure']
                    file.write(json.dumps(dict(info, reward=value))+'\n')
                    if terminated or truncated:
                        break
            # Part 1 看 30 秒內任意連續三秒的位置達標；Task A 另外看最後三秒位置加朝向。
            # 同一條軌跡保留兩種評分，不能拿兩個不同標準的成功率直接比較。
            time_to_hold = info['part1_time_to_hold']
            row = {'episode': episode, 'target_x': env.goal[0], 'target_y': env.goal[1],
                   'target_z': env.goal[2], 'target_yaw_deg': float(np.rad2deg(env.goal[3])),
                   'part1_success': bool(time_to_hold is not None and time_to_hold <= 30),
                   'time_to_hold': time_to_hold, 'task_a_success': info['success'],
                   'steps': info['step'], 'reward': total, 'failure': info['failure'],
                   'unsafe_no_failure_cost_reward': unsafe_total,
                   'final_distance': info['distance'], 'final_heading_error': info['heading_error']}
            rows.append(row)
            with (args.output / 'baseline_results.csv').open('w', newline='') as file:
                writer = csv.DictWriter(file, fieldnames=list(row))
                writer.writeheader()
                writer.writerows(rows)
            result = {'episodes': len(rows),
                      'part1_success_rate': float(np.mean([r['part1_success'] for r in rows])),
                      'task_a_success_rate': float(np.mean([r['task_a_success'] for r in rows])),
                      'mean_reward': float(np.mean([r['reward'] for r in rows]))}
            (args.output / 'summary.json').write_text(json.dumps(result, indent=2)+'\n')
            print(json.dumps(row), flush=True)
        print(json.dumps(result), flush=True)
    finally:
        env.close()


if __name__ == '__main__':
    main()
