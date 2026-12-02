"""Task A mathematics, actions and scoring; independent of ROS for testing."""
import itertools
import math
import numpy as np

# Task A 固定跑 300 步；每步真實等待 0.1 秒，成功看最後 30 步。
HORIZON = 300
DT = 0.1
GAMMA = 0.99
POSITION_TOLERANCE = 0.3
HEADING_TOLERANCE = math.radians(10)
# Simultaneous heading-frame translation and yaw. No hidden classical controller.
# 三個平移方向各有負、零、正速度，再配三種轉向，共 3⁴＝81 個動作。
ACTIONS = np.array(list(itertools.product((-0.6, 0.0, 0.6), repeat=3)), dtype=np.float32)
ACTIONS = np.array([(*xyz, yaw) for xyz in ACTIONS for yaw in (-0.8, 0.0, 0.8)],
                   dtype=np.float32)
OBS_SIZE = 16


def wrap(angle):
    return (angle + math.pi) % (2 * math.pi) - math.pi


def rotation(quaternion):
    x, y, z, w = quaternion
    norm = math.sqrt(x*x + y*y + z*z + w*w)
    if norm < 1e-10:
        raise ValueError('Invalid zero quaternion')
    x, y, z, w = x/norm, y/norm, z/norm, w/norm
    return np.array([
        [1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
        [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
        [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)],
    ], dtype=np.float64)


def euler(quaternion):
    matrix = rotation(quaternion)
    return (math.atan2(matrix[2, 1], matrix[2, 2]),
            math.asin(float(np.clip(-matrix[2, 0], -1, 1))),
            math.atan2(matrix[1, 0], matrix[0, 0]))


def heading_rotation(yaw):
    c, s = math.cos(yaw), math.sin(yaw)
    return np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])


# 位置範圍依講義；heading 內部用弧度，[-π, π) 就是 [-180°, 180°)。
def sample_goal(rng):
    return np.array([rng.uniform(-3, 5), rng.uniform(-3, 5), rng.uniform(1, 3),
                     rng.uniform(-math.pi, math.pi)], dtype=np.float64)


def observe(position, quaternion, body_velocity, angular_velocity, goal, previous_command, step):
    roll, pitch, yaw = euler(quaternion)
    to_heading = heading_rotation(yaw)
    error = to_heading @ (goal[:3] - position)
    # odom is body-frame, including roll/pitch. cmd_vel uses heading-frame.
    # odom 的速度跟著機體傾斜；先轉回世界，再轉成只跟隨機頭方向的座標。
    velocity = to_heading @ rotation(quaternion) @ body_velocity
    yaw_error = wrap(goal[3] - yaw)
    # 16 維：位置誤差 3、速度 3、朝向 sin/cos 2、角速度 1、姿態 2、前次指令 4、剩餘時間 1。
    # 各項縮放後輸入網路；sin/cos 可避免 +179° 與 -179° 看起來差很遠。
    obs = np.concatenate((error / np.array([5, 5, 3]), velocity / 2,
                          [math.sin(yaw_error), math.cos(yaw_error), angular_velocity[2] / 2,
                           roll / math.pi, pitch / math.pi],
                          previous_command / np.array([0.6, 0.6, 0.6, 0.8]),
                          [max(0.0, 1-step/HORIZON)])).astype(np.float32)
    return np.clip(obs, -10, 10)


# 越界或傾斜超過 60° 算失敗，允許提早結束；一般達標不能提早結束。
def failure_reason(position, quaternion):
    x, y, z = position
    roll, pitch, _ = euler(quaternion)
    if abs(x) > 10 or abs(y) > 10 or z < 0.2 or z > 6:
        return 'out_of_bounds'
    if abs(roll) > math.pi/3 or abs(pitch) > math.pi/3:
        return 'loss_of_attitude'
    return None


def reward(distance, heading_error, previous_distance, previous_heading_error,
           velocity, step, failed, final_success, version='safe'):
    """Dense progress + hold reward; failures pay a bounded absorbing-state cost.

    Time remaining is observed. The horizon is part of the finite-horizon task;
    the learner must not bootstrap beyond step 300.
    """
    position_hold = distance < POSITION_TOLERANCE
    aligned = abs(heading_error) < HEADING_TOLERANCE
    # 接近目標給進度獎勵；停在位置內再加分，同時對準朝向另加分。
    # 速度成本鼓勵穩定；final_success 只在第 300 步完成最後 30 步保持時成立。
    terms = {
        'position_progress': 2 * (previous_distance - distance),
        'heading_progress': 0.5 * (abs(previous_heading_error) - abs(heading_error)),
        'distance_cost': -min(distance, 10) / 5,
        'heading_cost': -0.2 * abs(heading_error) / math.pi,
        'velocity_cost': -0.02 * min(float(np.dot(velocity, velocity)), 4),
        'position_hold': 2.0 * position_hold,
        'pose_hold': 2.0 * (position_hold and aligned),
        'final_success': 30.0 * final_success,
        'failure': 0.0,
    }
    # 若提早失敗只停止扣分，可能反而鼓勵逃離；此項補上剩餘時間的折扣成本。
    if failed and version == 'safe':
        remaining = HORIZON-step
        # A conservative 5-unit cost per remaining step removes the incentive to
        # escape early to avoid future distance costs. Discount it like DQN does.
        terms['failure'] = -5 * (1-GAMMA**(remaining+1)) / (1-GAMMA)
    if version not in ('safe', 'unsafe_no_failure_cost'):
        raise ValueError('Unknown reward version')
    return float(sum(terms.values())), terms


def classical_command(position, goal, kp=0.5, max_speed=1.0, tolerance=0.2):
    """Exact fly_straight.py law: world errors sent to heading-frame commands.

    Deliberately preserves the starter's lack of heading compensation and yaw
    control; any improved baseline must be reported under a different name.
    """
    # 忠實保留老師原始 P 控制律：世界位置誤差直接當速度指令，沒有目標朝向回授。
    # 這個限制要留在 baseline，改良的 PD 必須另外標示，才能公平解釋比較結果。
    error = goal[:3] - position
    if np.linalg.norm(error) < tolerance:
        return np.zeros(4)
    xyz = kp * error
    speed = np.linalg.norm(xyz)
    if speed > max_speed:
        xyz *= max_speed / speed
    return np.array([*xyz, 0.0])
