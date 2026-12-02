"""Start isolated headless simulators for training; test.py never invokes this."""
import argparse
import os
from pathlib import Path
import signal
import socket
import subprocess
import time
from ament_index_python.packages import get_package_share_directory


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--instances',type=int,default=8)
    parser.add_argument('--domain-start',type=int,default=80)
    parser.add_argument('--master-port',type=int,default=11450)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    world=Path(get_package_share_directory('gazebo_ros'))/'worlds/empty.world'
    if not world.is_file():
        world=Path('/usr/share/gazebo-11/worlds/empty.world')
    if not world.is_file():
        raise FileNotFoundError('Official empty.world is missing; do not launch a world without a ground plane')
    processes=[]
    handles=[]
    try:
        for i in range(args.instances):
            with socket.socket() as probe:
                probe.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
                probe.bind(('127.0.0.1',args.master_port+i))
            env=dict(os.environ,ROS_DOMAIN_ID=str(args.domain_start+i),ROS_LOCALHOST_ONLY='1',
                     GAZEBO_MASTER_URI=f'http://127.0.0.1:{args.master_port+i}',
                     GAZEBO_MODEL_DATABASE_URI='')
            model_path=Path('/usr/share/gazebo-11/models')
            if model_path.is_dir():
                env['GAZEBO_MODEL_PATH']=str(model_path)+':'+env.get('GAZEBO_MODEL_PATH','')
            log=(args.output/f'simulator-{i}.log').open('w')
            handles.append(log)
            processes.append(subprocess.Popen(
                ['ros2','launch','nsysu_drone_bringup','nsysu_drone_gazebo.launch.py',
                 'use_gui:=false',f'world:={world}'],env=env,stdout=log,stderr=subprocess.STDOUT,
                start_new_session=True))
        print(f'Started {args.instances} simulators; ROS domains start at {args.domain_start}',flush=True)
        while True:
            if any(p.poll() is not None for p in processes):
                raise RuntimeError('A simulator exited; inspect the logs')
            time.sleep(2)
    except KeyboardInterrupt:
        pass
    finally:
        for p in processes:
            if p.poll() is None:
                os.killpg(p.pid,signal.SIGINT)
        for p in processes:
            try:
                p.wait(timeout=12)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid,signal.SIGKILL)
                p.wait()
        for file in handles:
            file.close()


if __name__=='__main__':
    main()
