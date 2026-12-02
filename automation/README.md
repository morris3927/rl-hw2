# Native simulator infrastructure

These scripts are infrastructure checks, not a completed HW2 submission. They do not include an RL learner or replace the required 20-run baseline and 100-episode evaluation.

The remote workspace is `~/rl_hw2/`. The user account has no sudo permission. ROS 2 Humble and Gazebo Classic are installed in a private Conda environment; no system installation or Docker is required. Humble is supported by the starter repository. Compatibility with the grading environment's Iron installation still needs validation.

## Environment and build

The initial environment was created using the host's existing Conda:

```bash
/opt/miniconda3/bin/conda create --yes --prefix "$HOME/rl_hw2/env" \
  --override-channels --channel robostack-humble --channel conda-forge \
  ros-humble-ros-base ros-humble-gazebo-ros-pkgs ros-humble-xacro \
  ros-humble-robot-state-publisher ros-humble-joint-state-publisher \
  colcon-common-extensions compilers cmake ninja
bash ~/rl_hw2/tools/build_native.sh
```

An explicit package snapshot is kept remotely in `~/rl_hw2/logs/native-environment-explicit.txt`. It records the actual package versions rather than relying on the unpinned initial solve.

## Launch and smoke test

Copy these scripts to `~/rl_hw2/tools/`. Launch a simulator:

```bash
HW2_INSTANCE=0 bash ~/rl_hw2/tools/launch_native.sh
```

In another shell:

```bash
export HW2_INSTANCE=0
source ~/rl_hw2/tools/native_runtime.sh
python ~/rl_hw2/tools/smoke_native.py --steps 50 --output ~/rl_hw2/logs/smoke.json
```

Each instance uses a distinct ROS domain (`80 + instance`) and Gazebo master port (`11450 + instance`). This isolates topics and services, including `/reset_world`, between processes. Do not launch two simulators with the same instance number.

The smoke test performs two official reset sequences and two movement episodes. It checks the position immediately after `/reset_world` (before the core sequence), state 1 and airborne height after takeoff, the direction of motion, odometry availability, elapsed control timing and simulation clock speed. Under disturbance, a successful world reset does not imply an exactly zero horizontal position after the subsequent takeoff, so the two positions are logged separately. It does not test learning performance. Movement uses velocity commands with position control disabled.

## Parallel benchmark

Stop any manually launched instances 0–3 first. The benchmark owns and cleans up its simulator process groups:

```bash
/usr/bin/python3 ~/rl_hw2/tools/benchmark_native.py --counts 1 2 4 --steps 100
```

Results are written to `~/rl_hw2/logs/benchmark-<timestamp>/`. Each environment runs two control episodes; alternating environments move in opposite x directions as an additional check against topic mixing. `summary.json` includes control-phase throughput and end-to-end throughput with startup/reset. Neither includes a learner, so these numbers must not be described as measured DQN training speed.

The initial benchmark uses upstream zero disturbance. To switch to the reference disturbance, stop all simulator instances, run the following, then relaunch:

```bash
/usr/bin/python3 ~/rl_hw2/tools/set_disturbance.py --scale 1
```

The workspace uses symlink installation; the modified YAML is read at the next launch. Check the plugin startup log for the actual loaded values. Benchmark outputs record the source YAML values as metadata. `--scale 0` selects zero noise (with drift resampling time still 5 s); the untouched upstream default instead uses 50 s.

These benchmarks use no camera rendering. Without a display, Gazebo disables the cameras while the physics, pose, odometry and drone control plugin remain available. Task A does not use camera observations. GUI/screenshots and full task evaluation still require verification.
