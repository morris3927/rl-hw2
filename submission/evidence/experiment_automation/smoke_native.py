"""Exercise real ROS/Gazebo: discovery, official reset, timed control and reset isolation.

This is an infrastructure check, not an assignment evaluation or a trained policy.
Run in a shell configured with native_runtime.sh. Results are JSON for auditability.
"""
import argparse
import json
import math
import time
from pathlib import Path

import rclpy
from geometry_msgs.msg import Pose, Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rosgraph_msgs.msg import Clock
from std_msgs.msg import Bool, Empty, Int8
from std_srvs.srv import Empty as EmptyService


class Smoke(Node):
    def __init__(self):
        super().__init__('hw2_native_smoke')
        self.pose = None
        self.odom = None
        self.state = None
        self.sim_time = None
        self.pose_count = 0
        self.pubs = {
            key: self.create_publisher(kind, '/simple_drone/' + key, 1)
            for key, kind in [('cmd_vel', Twist), ('land', Empty), ('reset', Empty),
                              ('takeoff', Empty), ('posctrl', Bool)]
        }
        self.create_subscription(Pose, '/simple_drone/gt_pose', self.on_pose,
                                 qos_profile_sensor_data)
        self.create_subscription(Odometry, '/simple_drone/odom', self.on_odom,
                                 qos_profile_sensor_data)
        self.create_subscription(Int8, '/simple_drone/state', self.on_state,
                                 qos_profile_sensor_data)
        self.create_subscription(Clock, '/clock', self.on_clock, qos_profile_sensor_data)
        self.reset_world = self.create_client(EmptyService, '/reset_world')

    def on_pose(self, msg):
        self.pose = msg
        self.pose_count += 1

    def on_odom(self, msg):
        self.odom = msg

    def on_state(self, msg):
        self.state = msg.data

    def on_clock(self, msg):
        self.sim_time = msg.clock.sec + msg.clock.nanosec * 1e-9

    def spin_for(self, duration):
        end = time.monotonic() + duration
        while (left := end - time.monotonic()) > 0:
            rclpy.spin_once(self, timeout_sec=left)

    def wait_until(self, predicate, timeout, reason):
        end = time.monotonic() + timeout
        while not predicate():
            if time.monotonic() >= end:
                raise TimeoutError(reason)
            rclpy.spin_once(self, timeout_sec=min(0.1, end - time.monotonic()))

    def official_reset(self):
        self.wait_until(lambda: all(p.get_subscription_count() > 0 for p in self.pubs.values()),
                        45, 'Plugin command subscriptions were not discovered')
        self.wait_until(lambda: self.pose is not None and self.odom is not None
                        and self.state is not None, 20, 'Missing pose/odom/state')
        # Mode selection occurs BEFORE the immutable core sequence.
        self.pubs['posctrl'].publish(Bool(data=False))
        self.spin_for(0.1)
        for attempt in range(3):
            self.pubs['cmd_vel'].publish(Twist())
            self.spin_for(0.1)
            self.pubs['land'].publish(Empty())
            self.wait_until(lambda: self.state == 0, 15, 'Land did not reach state 0')
            if not self.reset_world.wait_for_service(timeout_sec=10):
                raise TimeoutError('/reset_world unavailable')
            future = self.reset_world.call_async(EmptyService.Request())
            self.wait_until(future.done, 10, '/reset_world timed out')
            future.result()
            # Before the core, process pose samples to verify the world reset itself.
            # A drifted takeoff endpoint must not be confused with a failed world reset.
            self.spin_for(0.05)
            world_reset_pose = self.position()
            if math.hypot(*world_reset_pose[:2]) > 0.02:
                raise RuntimeError(f'/reset_world did not return to spawn: {world_reset_pose}')
            self.pubs['reset'].publish(Empty())
            self.spin_for(0.5)
            self.pubs['takeoff'].publish(Empty())
            self.spin_for(1.0)
            # No additional wait/command after the last core wait.
            if self.state == 1:
                return {'attempts': attempt + 1, 'pose': self.position(), 'state': self.state,
                        'world_reset_pose': world_reset_pose}
        raise RuntimeError('Official reset never ended in state 1')

    def position(self):
        p = self.pose.position
        return [p.x, p.y, p.z]

    def run(self, steps, horizontal_speed):
        resets = []
        samples = []
        # Two episodes verify that reset moves a drone back after commanded motion.
        for episode in range(2):
            resets.append(self.official_reset())
            wall_start = time.monotonic()
            sim_start = self.sim_time
            intervals = []
            for step in range(steps):
                started = time.monotonic()
                command = Twist()
                command.linear.x = horizontal_speed
                command.linear.z = max(-0.4, min(0.4, 0.7 * (1.5 - self.pose.position.z)))
                # Exactly one cmd_vel, followed by at least 0.1 elapsed seconds.
                self.pubs['cmd_vel'].publish(command)
                self.spin_for(0.1)
                intervals.append(time.monotonic() - started)
            wall_elapsed = time.monotonic() - wall_start
            sim_elapsed = self.sim_time - sim_start
            velocity = self.odom.twist.twist.linear
            samples.append({
                'episode': episode, 'steps': steps, 'wall_seconds': wall_elapsed,
                'sim_seconds': sim_elapsed, 'sim_to_wall_ratio': sim_elapsed / wall_elapsed,
                'steps_per_second': steps / wall_elapsed, 'end_pose': self.position(),
                'odom_body_velocity': [velocity.x, velocity.y, velocity.z],
                'minimum_step_seconds': min(intervals), 'maximum_step_seconds': max(intervals),
            })
        for reset in resets:
            x, y, z = reset['pose']
            if not 0.2 < z < 3.0:
                raise RuntimeError(f'Takeoff did not end airborne: {reset}')
        for sample in samples:
            if sample['minimum_step_seconds'] < 0.1:
                raise RuntimeError('A control step did not wait 0.1 elapsed seconds')
            if sample['end_pose'][0] * horizontal_speed <= 0:
                raise RuntimeError('Drone did not move in its own commanded direction')
        return {'resets': resets, 'samples': samples, 'pose_callbacks': self.pose_count,
                'horizontal_speed': horizontal_speed}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--steps', type=int, default=50)
    parser.add_argument('--horizontal-speed', type=float, default=0.3)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.steps < 1:
        parser.error('--steps must be positive')
    rclpy.init()
    node = Smoke()
    try:
        result = node.run(args.steps, args.horizontal_speed)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2) + '\n')
        print(json.dumps(result, indent=2), flush=True)
    finally:
        node.pubs['cmd_vel'].publish(Twist())
        node.spin_for(0.1)
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
