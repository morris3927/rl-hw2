"""Gymnasium Task A. The caller starts ROS/Gazebo; this env never launches it."""
import math
import time
import gymnasium as gym
import numpy as np
from gymnasium import spaces
from task import (ACTIONS, OBS_SIZE, HORIZON, POSITION_TOLERANCE, HEADING_TOLERANCE,
                  euler, observe, failure_reason, sample_goal, reward, wrap)


# Gym 介面：reset 開始新一局；step 執行動作並回傳觀測、獎勵與結束原因。
class DroneEnv(gym.Env):
    metadata = {'render_modes': []}

    def __init__(self, reward_version='safe'):
        import rclpy
        from ros_bridge import DroneBridge
        self.owns_context = not rclpy.ok()
        if self.owns_context:
            rclpy.init(args=[])
        self.bridge = DroneBridge()
        self.observation_space = spaces.Box(-10, 10, shape=(OBS_SIZE,), dtype=np.float32)
        self.action_space = spaces.Discrete(len(ACTIONS))
        self.reward_version = reward_version
        self.finished = True

    def _observation(self, snapshot):
        return observe(*snapshot, self.goal, self.previous_command, self.steps)

    def reset(self, *, seed=None, options=None):
        # 使用 Gym 自己的亂數產生器；評估時 options 可指定由 CLI seed 預先抽好的目標。
        super().reset(seed=seed)
        self.goal = sample_goal(self.np_random)
        if options and 'goal' in options:
            self.goal = np.asarray(options['goal'], dtype=np.float64)
        if seed is not None:
            self.action_space.seed(seed)
        # 每一局都真正回到起點，不能接著上一局的位置繼續測。
        reset_info = self.bridge.official_reset()
        self.steps = self.hold = self.position_hold = 0
        self.first_position_hold_time = None
        self.position_hold_start = None
        self.previous_command = np.zeros(4)
        snapshot = self.bridge.snapshot()
        self.distance = float(np.linalg.norm(self.goal[:3]-snapshot[0]))
        self.heading_error = wrap(self.goal[3]-euler(snapshot[1])[2])
        self.wall_start = time.monotonic()
        self.finished = False
        return self._observation(snapshot), {'goal': self.goal.tolist(), 'reset': reset_info}

    def step(self, action):
        if not self.action_space.contains(action):
            raise ValueError(f'Invalid discrete action {action}')
        return self.step_command(ACTIONS[int(action)])

    def step_command(self, command):
        if self.finished:
            raise RuntimeError('Call reset before stepping a completed episode')
        command = np.asarray(command, dtype=np.float64)
        if command.shape != (4,) or not np.isfinite(command).all():
            raise ValueError('Command must contain four finite values')
        duration = self.bridge.control_step(command)
        self.steps += 1
        snapshot = self.bridge.snapshot()
        position, quaternion, velocity, _ = snapshot
        distance = float(np.linalg.norm(self.goal[:3]-position))
        heading_error = wrap(self.goal[3]-euler(quaternion)[2])
        position_ok = distance < POSITION_TOLERANCE
        pose_ok = position_ok and abs(heading_error) < HEADING_TOLERANCE
        # 任一步位置或朝向超標就歸零；第 300 步時累積至少 30 才算 Task A 成功。
        self.hold = self.hold+1 if pose_ok else 0
        self.position_hold = self.position_hold+1 if position_ok else 0
        now = time.monotonic()
        # Part 1 另計「任意連續三秒位置停穩」，使用真實時間，且不要求 heading。
        if not position_ok:
            self.position_hold_start = None
        elif self.position_hold_start is None:
            self.position_hold_start = now
        if (self.position_hold_start is not None and now-self.position_hold_start >= 3.0
                and self.first_position_hold_time is None):
            self.first_position_hold_time = time.monotonic()-self.wall_start
        reason = failure_reason(position, quaternion)
        terminated = reason is not None
        # terminated 表示越界／姿態失敗；truncated 表示正常用完 300 步。
        truncated = self.steps >= HORIZON and not terminated
        success = bool(truncated and self.hold >= 30)
        value, terms = reward(distance, heading_error, self.distance, self.heading_error,
                              velocity, self.steps, terminated, success, self.reward_version)
        self.distance, self.heading_error = distance, heading_error
        self.previous_command = command.copy()
        self.finished = terminated or truncated
        info = {'step': self.steps, 'success': success, 'failure': reason,
                'distance': distance, 'heading_error': heading_error,
                'position': position.tolist(), 'goal': self.goal.tolist(),
                'quaternion': quaternion.tolist(), 'body_velocity': velocity.tolist(),
                'angular_velocity': snapshot[3].tolist(),
                'command': command.tolist(), 'hold_steps': self.hold,
                'part1_time_to_hold': self.first_position_hold_time,
                'step_wall_seconds': duration, 'reward_terms': terms,
                'elapsed_wall_seconds': time.monotonic()-self.wall_start}
        return self._observation(snapshot), value, terminated, truncated, info

    def close(self):
        import rclpy
        self.bridge.close()
        if self.owns_context and rclpy.ok():
            rclpy.shutdown()
