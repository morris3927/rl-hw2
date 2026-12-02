"""ROS transport, official reset and real elapsed-time control for the drone."""
import math
import time
import numpy as np
import rclpy
from geometry_msgs.msg import Pose, Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rosgraph_msgs.msg import Clock
from std_msgs.msg import Bool, Empty, Int8
from std_srvs.srv import Empty as EmptyService


class DroneTransportError(RuntimeError):
    """No reliable observation was available; this is not a policy failure."""


# 這層只負責 ROS 通訊、官方重設與實際等待；任務評分放在 drone_env.py。
class DroneBridge(Node):
    def __init__(self):
        super().__init__('hw2_drone_controller')
        self.pose = self.odom = self.state = self.sim_time = None
        self.pose_received = self.odom_received = 0.0
        self.pubs = {key: self.create_publisher(kind, '/simple_drone/'+key, 1)
                     for key, kind in [('cmd_vel', Twist), ('land', Empty), ('reset', Empty),
                                       ('takeoff', Empty), ('posctrl', Bool)]}
        self.create_subscription(Pose, '/simple_drone/gt_pose', self.on_pose, qos_profile_sensor_data)
        self.create_subscription(Odometry, '/simple_drone/odom', self.on_odom, qos_profile_sensor_data)
        self.create_subscription(Int8, '/simple_drone/state', self.on_state, qos_profile_sensor_data)
        self.create_subscription(Clock, '/clock', self.on_clock, qos_profile_sensor_data)
        self.reset_service = self.create_client(EmptyService, '/reset_world')

    def on_pose(self, message):
        self.pose = message
        self.pose_received = time.monotonic()

    def on_odom(self, message):
        self.odom = message
        self.odom_received = time.monotonic()

    def on_state(self, message):
        self.state = message.data

    def on_clock(self, message):
        self.sim_time = message.clock.sec + message.clock.nanosec*1e-9

    # spin_once 可能一收到訊息就返回；用 monotonic 時鐘反覆檢查，才真的等滿時間。
    def spin_for(self, seconds):
        end = time.monotonic() + seconds
        while (left := end-time.monotonic()) > 0:
            rclpy.spin_once(self, timeout_sec=left)

    def wait(self, predicate, timeout, message):
        deadline = time.monotonic()+timeout
        while not predicate():
            left = deadline-time.monotonic()
            if left <= 0:
                raise TimeoutError(message)
            rclpy.spin_once(self, timeout_sec=min(0.1, left))

    def publish_command(self, command):
        message = Twist()
        message.linear.x, message.linear.y, message.linear.z, message.angular.z = map(float, command)
        self.pubs['cmd_vel'].publish(message)

    def snapshot(self):
        if self.pose is None or self.odom is None:
            raise RuntimeError('Missing drone observations')
        p, q, v, a = (self.pose.position, self.pose.orientation,
                      self.odom.twist.twist.linear, self.odom.twist.twist.angular)
        return (np.array([p.x, p.y, p.z]), np.array([q.x, q.y, q.z, q.w]),
                np.array([v.x, v.y, v.z]), np.array([a.x, a.y, a.z]))

    # plugin reset 不會把無人機搬回起點，因此 Part 1 和 RL 都必須共用完整流程。
    def official_reset(self):
        # 發布前先確認訂閱端已連上，避免第一次 takeoff/reset 訊息直接遺失。
        self.wait(lambda: all(p.get_subscription_count() for p in self.pubs.values()),
                  60, 'Plugin publishers not matched')
        self.wait(lambda: self.pose is not None and self.odom is not None and self.state is not None,
                  20, 'Missing pose, odom or state')
        self.pubs['posctrl'].publish(Bool(data=False))
        self.spin_for(0.1)
        for attempt in range(3):
            # 先清掉上一局持續執行的指令，再降落、搬回出生點。
            self.publish_command(np.zeros(4))
            self.spin_for(0.1)
            self.pubs['land'].publish(Empty())
            self.wait(lambda: self.state == 0, 15, 'Landing did not reach state 0')
            if not self.reset_service.wait_for_service(timeout_sec=10):
                raise TimeoutError('/reset_world unavailable')
            future = self.reset_service.call_async(EmptyService.Request())
            self.wait(future.done, 10, '/reset_world timed out')
            future.result()
            # Additional checks are BEFORE the immutable core sequence.
            self.spin_for(0.05)
            spawn = self.snapshot()[0]
            if math.hypot(*spawn[:2]) > 0.02:
                raise RuntimeError(f'World reset position check failed: {spawn}')
            # 官方核心順序不可改：reset → 等 0.5 秒 → takeoff → 等 1.0 秒。
            self.pubs['reset'].publish(Empty())
            self.spin_for(0.5)
            self.pubs['takeoff'].publish(Empty())
            self.spin_for(1.0)
            takeoff_position = self.snapshot()[0]
            if self.state == 1 and 0.2 < takeoff_position[2] < 6.0:
                return {'attempts': attempt+1, 'world_reset_position': spawn.tolist(),
                        'takeoff_position': takeoff_position.tolist()}
        raise RuntimeError('Official reset did not finish airborne in state 1; check ground plane, world and timing')

    # 一個控制步只送一次 cmd_vel；重送會讓 plugin 重抽擾動，改變實驗條件。
    def control_step(self, command):
        started = time.monotonic()
        self.publish_command(command)
        self.spin_for(0.1)
        if time.monotonic()-self.pose_received > 0.5 or time.monotonic()-self.odom_received > 0.5:
            raise DroneTransportError('Stale pose or odometry; simulator may have stopped')
        return time.monotonic()-started

    def close(self):
        if rclpy.ok():
            self.publish_command(np.zeros(4))
            self.spin_for(0.1)
        self.destroy_node()
