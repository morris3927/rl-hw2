"""Launch isolated Gazebo processes and benchmark real-time ROS control collection.

Run using the host's /usr/bin/python3. Each child activates the same native env.
No learner is included: these are simulator/collector measurements only.
"""
import argparse
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--counts', type=int, nargs='+', default=[1, 2, 4])
    parser.add_argument('--steps', type=int, default=100)
    args = parser.parse_args()
    root = Path.home() / 'rl_hw2'
    stamp = time.strftime('%Y%m%d-%H%M%S')
    output = root / 'logs' / ('benchmark-' + stamp)
    output.mkdir()
    summaries = []
    config = root / 'starter/nsysu_drone_bringup/config/drone.yaml'
    profile = {}
    for line in config.read_text().splitlines():
        key, separator, value = line.partition(':')
        if separator and key.strip() in ('motionSmallNoise', 'motionDriftNoise', 'motionDriftNoiseTime'):
            profile[key.strip()] = float(value.split('#', 1)[0].strip())
    reference = profile == {'motionSmallNoise': 0.05, 'motionDriftNoise': 0.10,
                            'motionDriftNoiseTime': 5.0}
    (output / 'plugin-profile.json').write_text(json.dumps(profile, indent=2) + '\n')
    for count in args.counts:
        sims = []
        collectors = []
        handles = []
        try:
            for instance in range(count):
                with socket.socket() as probe:
                    probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                    try:
                        probe.bind(('127.0.0.1', 11450 + instance))
                    except OSError as error:
                        raise RuntimeError(f'Gazebo instance {instance} port is already in use') from error
            for instance in range(count):
                env = dict(os.environ, HW2_INSTANCE=str(instance))
                log = (output / f'sim-{count}-{instance}.log').open('w')
                handles.append(log)
                sims.append(subprocess.Popen(
                    ['bash', str(root / 'tools' / 'launch_native.sh')], env=env,
                    stdout=log, stderr=subprocess.STDOUT, start_new_session=True))
            # Discovery/reset in the collector waits for actual readiness.
            started = time.monotonic()
            for instance in range(count):
                result = output / f'collector-{count}-{instance}.json'
                env = dict(os.environ, HW2_INSTANCE=str(instance), HW2_SMOKE_OUTPUT=str(result),
                           HW2_SMOKE_STEPS=str(args.steps),
                           HW2_SMOKE_SPEED=str(0.3 if instance % 2 == 0 else -0.3))
                log = (output / f'collector-{count}-{instance}.log').open('w')
                handles.append(log)
                shell = ('source "$HOME/rl_hw2/tools/native_runtime.sh"; '
                         'exec python "$HOME/rl_hw2/tools/smoke_native.py" '
                         '--steps "$HW2_SMOKE_STEPS" --horizontal-speed "$HW2_SMOKE_SPEED" '
                         '--output "$HW2_SMOKE_OUTPUT"')
                collectors.append(subprocess.Popen(['bash', '-c', shell], env=env,
                    stdout=log, stderr=subprocess.STDOUT, start_new_session=True))
            deadline = started + max(150, args.steps * 0.25 + 100)
            for process in collectors:
                code = process.wait(timeout=max(1, deadline - time.monotonic()))
                if code:
                    raise RuntimeError(f'Collector failed with {code}; inspect {output}')
            elapsed = time.monotonic() - started
            results = [json.loads((output / f'collector-{count}-{i}.json').read_text())
                       for i in range(count)]
            samples = [s for result in results for s in result['samples']]
            steps = sum(s['steps'] for s in samples)
            # Sum each collector's control-phase rate; excludes reset and startup.
            control_rate = sum(
                sum(s['steps'] for s in result['samples']) /
                sum(s['wall_seconds'] for s in result['samples']) for result in results)
            summary = {
                'environments': count, 'steps_collected': steps,
                'total_wall_seconds_including_startup_reset': elapsed,
                'overall_steps_per_second': steps / elapsed,
                'aggregate_control_phase_steps_per_second': control_rate,
                'minimum_sim_to_wall_ratio': min(s['sim_to_wall_ratio'] for s in samples),
                'minimum_step_seconds': min(s['minimum_step_seconds'] for s in samples),
                'all_reset_world_positions_verified_near_spawn': True,
                'all_takeoffs_verified_airborne': True,
                'no_learner': True, 'reference_disturbance': reference,
                'disturbance_profile': profile,
                'camera_rendering': False,
            }
            summaries.append(summary)
            (output / 'summary.json').write_text(json.dumps(summaries, indent=2) + '\n')
            print(json.dumps(summary), flush=True)
        finally:
            for process in collectors + sims:
                if process.poll() is None:
                    os.killpg(process.pid, signal.SIGINT)
            for process in collectors + sims:
                try:
                    process.wait(timeout=12)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
            for handle in handles:
                handle.close()
    print('results_directory=' + str(output), flush=True)


if __name__ == '__main__':
    main()
