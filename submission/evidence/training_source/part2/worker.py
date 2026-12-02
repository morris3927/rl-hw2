"""One collector per ROS domain. Each owns its Gym and ROS context."""
import os
import traceback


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
