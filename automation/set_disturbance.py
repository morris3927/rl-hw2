"""Set the plugin YAML before restarting Gazebo; does not change a running instance."""
import argparse
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scale', type=float, default=1.0)
    parser.add_argument('--yaml', type=Path, default=Path.home() /
                        'rl_hw2/starter/nsysu_drone_bringup/config/drone.yaml')
    args = parser.parse_args()
    if args.scale < 0:
        parser.error('--scale must be nonnegative')
    values = {'motionSmallNoise': 0.05 * args.scale, 'motionDriftNoise': 0.10 * args.scale,
              'motionDriftNoiseTime': 5.0}
    text = args.yaml.read_text()
    updated = []
    seen = set()
    for line in text.splitlines():
        key, separator, _ = line.partition(':')
        if separator and key.strip() in values:
            seen.add(key.strip())
            line = f'{key.strip()}: {values[key.strip()]}'
        updated.append(line)
    if seen != set(values):
        raise RuntimeError('YAML does not contain all expected disturbance keys')
    args.yaml.write_text('\n'.join(updated) + '\n')
    print(values)


if __name__ == '__main__':
    main()
