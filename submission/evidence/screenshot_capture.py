"""Capture actual Gazebo GUI evidence in an isolated extra simulator instance.

Requires the native environment and Xvfb already installed. Uses a non-colliding
target marker for visualization only, and never changes the shared plugin YAML.
"""
import argparse
import ctypes
import ctypes.util
import json
import os
from pathlib import Path
import signal
import subprocess
import time
import rclpy
from gazebo_msgs.srv import SpawnEntity
from PIL import ImageGrab


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',type=Path,required=True)
    parser.add_argument('--display',type=int,default=188)
    parser.add_argument('--output-name',default='gui_evidence_complete')
    args = parser.parse_args()
    root = args.run.parents[1]
    output = args.run/'part1'/args.output_name
    output.mkdir(exist_ok=False)
    processes,handles = [],[]
    env = dict(os.environ,DISPLAY=f':{args.display}',QT_QPA_PLATFORM='xcb',
               QT_X11_NO_MITSHM='1',LIBGL_ALWAYS_SOFTWARE='1')
    def start(command,name,environment):
        file = (output/(name+'.log')).open('w')
        handles.append(file)
        process = subprocess.Popen(command,env=environment,stdout=file,stderr=subprocess.STDOUT,
                                   start_new_session=True)
        processes.append(process)
        return process
    node = None
    try:
        start(['/usr/bin/Xvfb',env['DISPLAY'],'-screen','0','1600x1000x24','-nolisten','tcp'],
              'xvfb',env)
        start(['bash',str(root/'tools/launch_native.sh')],'simulator',dict(env,DISPLAY=''))
        rclpy.init(args=[])
        node = rclpy.create_node('hw2_visual_target')
        client = node.create_client(SpawnEntity,'/spawn_entity')
        if not client.wait_for_service(timeout_sec=60):
            raise TimeoutError('Visual evidence simulator did not start')
        request = SpawnEntity.Request()
        request.name = 'TARGET_x5_y3_z2'
        request.reference_frame = 'world'
        request.initial_pose.position.x = 5.0
        request.initial_pose.position.y = 3.0
        request.initial_pose.position.z = 2.0
        request.initial_pose.orientation.w = 1.0
        request.xml = '''<sdf version="1.6"><model name="TARGET_x5_y3_z2">
          <static>true</static><link name="visual_only">
          <visual name="goal_sphere"><geometry><sphere><radius>0.3</radius></sphere></geometry>
          <material><ambient>1 0.1 0.1 0.5</ambient><diffuse>1 0.1 0.1 0.5</diffuse></material>
          <transparency>0.5</transparency></visual></link></model></sdf>'''
        future = client.call_async(request)
        rclpy.spin_until_future_complete(node,future,timeout_sec=15)
        if not future.done() or not future.result().success:
            raise RuntimeError('Could not spawn the visual target marker')
        gui = start(['gzclient','--verbose'],'gzclient',env)
        controller = start(['python',str(args.run/'source/part1/run_baseline.py'),
                            '--episodes','1','--seed','32001','--goal','5','3','2','0',
                            '--output',str(output/'flight')],'flight',env)
        time.sleep(8)
        # Resize the real GUI window via X11. No image manipulation is applied.
        x11 = ctypes.CDLL(ctypes.util.find_library('X11'))
        x11.XOpenDisplay.restype = ctypes.c_void_p
        x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
        display = x11.XOpenDisplay(env['DISPLAY'].encode())
        x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
        x11.XDefaultRootWindow.restype = ctypes.c_ulong
        root_window = x11.XDefaultRootWindow(display)
        root_return, parent_return = ctypes.c_ulong(), ctypes.c_ulong()
        children = ctypes.POINTER(ctypes.c_ulong)()
        count = ctypes.c_uint()
        x11.XQueryTree.argtypes = [ctypes.c_void_p,ctypes.c_ulong,
            ctypes.POINTER(ctypes.c_ulong),ctypes.POINTER(ctypes.c_ulong),
            ctypes.POINTER(ctypes.POINTER(ctypes.c_ulong)),ctypes.POINTER(ctypes.c_uint)]
        x11.XQueryTree(display,root_window,ctypes.byref(root_return),ctypes.byref(parent_return),
                       ctypes.byref(children),ctypes.byref(count))
        x11.XFetchName.argtypes = [ctypes.c_void_p,ctypes.c_ulong,ctypes.POINTER(ctypes.c_char_p)]
        x11.XMoveResizeWindow.argtypes = [ctypes.c_void_p,ctypes.c_ulong,ctypes.c_int,
                                         ctypes.c_int,ctypes.c_uint,ctypes.c_uint]
        for index in range(count.value):
            name = ctypes.c_char_p()
            x11.XFetchName(display,children[index],ctypes.byref(name))
            if name.value and b'Gazebo' in name.value:
                x11.XMoveResizeWindow(display,children[index],0,0,1600,1000)
        x11.XFlush.argtypes = [ctypes.c_void_p]
        x11.XFlush(display)
        cameras = subprocess.run(['gz','camera','-l'],env=env,capture_output=True,text=True,timeout=15)
        (output/'cameras.txt').write_text(cameras.stdout+cameras.stderr)
        for line in cameras.stdout.splitlines():
            camera = line.strip()
            if 'camera' in camera.lower() and not camera.startswith(('[' ,'Gazebo')):
                subprocess.run(['gz','camera','-c',camera,'-f','/simple_drone'],env=env,
                               capture_output=True,timeout=10)
        for index in range(3):
            if gui.poll() is not None:
                raise RuntimeError('Gazebo GUI exited; inspect gzclient.log')
            ImageGrab.grab(xdisplay=env['DISPLAY']).save(output/f'gazebo_{index+1:02d}.png')
            time.sleep(5)
        controller.wait(timeout=40)
        if controller.returncode:
            raise RuntimeError('Screenshot flight controller failed')
        (output/'metadata.json').write_text(json.dumps(
            {'kind':'actual Gazebo GUI capture','display':env['DISPLAY'],
             'target':[5,3,2],'target_marker':'visual-only sphere, no collision geometry',
             'controller':'starter P law','headless_simulator':True},indent=2)+'\n')
    finally:
        if node:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
        for process in reversed(processes):
            if process.poll() is None:
                os.killpg(process.pid,signal.SIGINT)
        for process in reversed(processes):
            try:
                process.wait(timeout=12)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid,signal.SIGKILL)
                process.wait()
        for file in handles:
            file.close()


if __name__ == '__main__':
    main()
