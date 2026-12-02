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

    def official_reset(self):
        self.wait(lambda: all(p.get_subscription_count() for p in self.pubs.values()),
                  60, 'Plugin publishers not matched')
        self.wait(lambda: self.pose is not None and self.odom is not None and self.state is not None,
                  20, 'Missing pose, odom or state')
        self.pubs['posctrl'].publish(Bool(data=False))
        self.spin_for(0.1)
        for attempt in range(3):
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
            self.pubs['reset'].publish(Empty())
            self.spin_for(0.5)
            self.pubs['takeoff'].publish(Empty())
            self.spin_for(1.0)
            if self.state == 1:
                return {'attempts': attempt+1, 'world_reset_position': spawn.tolist(),
                        'takeoff_position': self.snapshot()[0].tolist()}
        raise RuntimeError('Official reset did not finish in state 1')

    def control_step(self, command):
        started = time.monotonic()
        self.publish_command(command)
        self.spin_for(0.1)
        if time.monotonic()-self.pose_received > 0.5 or time.monotonic()-self.odom_received > 0.5:
            raise RuntimeError('Stale pose or odometry; simulator may have stopped')
        return time.monotonic()-started

    def close(self):
        if rclpy.ok():
            self.publish_command(np.zeros(4))
            self.spin_for(0.1)
        self.destroy_node()
