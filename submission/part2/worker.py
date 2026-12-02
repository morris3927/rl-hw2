"""One collector per ROS domain. Each owns its Gym and ROS context."""
import os
import traceback


# 每個子程序使用不同 ROS domain，避免一個控制器誤控到另一個模擬器。
def worker(connection, domain, seed, reward_version):
    os.environ['ROS_DOMAIN_ID'] = str(domain)
    os.environ['ROS_LOCALHOST_ONLY'] = '1'
    env = None
    try:
        from drone_env import DroneEnv
        env = DroneEnv(reward_version=reward_version)
        first = True
        while True:
            kind, payload = connection.recv()
            if kind == 'close':
                break
            if kind == 'reset':
                # 第一局設 seed；後續沿用同一 RNG 的狀態，避免每局重抽一樣的目標。
                result = env.reset(seed=seed if first else None)
                first = False
            elif kind == 'step':
                result = env.step(payload)
            else:
                raise ValueError(kind)
            connection.send(('ok', result))
    except (EOFError, KeyboardInterrupt):
        pass
    except BaseException:
        connection.send(('error', traceback.format_exc()))
    finally:
        if env is not None:
            env.close()
        connection.close()
