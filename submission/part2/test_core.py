"""Checks for frame transforms, finite-horizon scoring, DDQN and resume state."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import contextlib
import io
import json
import numpy as np
import torch
from gymnasium import spaces
from agent import Agent, Config, targets
from drone_env import DroneEnv
from task import ACTIONS, OBS_SIZE, HORIZON, observe, sample_goal, reward


class FakeBridge:
    def __init__(self):
        self.position = np.array([0.,0.,1.])

    def snapshot(self):
        return self.position.copy(), np.array([0.,0.,0.,1.]), np.zeros(3), np.zeros(3)

    def official_reset(self):
        return {}

    def control_step(self, command):
        return 0.1


class CoreTests(unittest.TestCase):
    def test_body_to_heading_removes_roll_pitch_but_preserves_commands(self):
        yaw = np.pi/2
        q = [0,0,np.sin(yaw/2),np.cos(yaw/2)]
        obs = observe(np.array([0,0,1]), q, np.array([1,0,0]), np.zeros(3),
                      np.array([0,5,1,yaw]), np.zeros(4), 0)
        np.testing.assert_allclose(obs[:3], [1,0,0], atol=1e-6)
        np.testing.assert_allclose(obs[3:6], [.5,0,0], atol=1e-6)
        self.assertEqual(obs.shape, (OBS_SIZE,))
        # A rolled drone's body-y velocity has a vertical world component.
        q = [np.sin(np.pi/8),0,0,np.cos(np.pi/8)]
        obs = observe(np.array([0,0,1]), q, np.array([0,1,0]), np.zeros(3),
                      np.array([0,0,1,0]), np.zeros(4), 0)
        self.assertAlmostEqual(float(obs[5]), np.sqrt(.5)/2, places=6)

    def test_seed_controls_goal_positions_and_headings(self):
        a,b = np.random.default_rng(12),np.random.default_rng(12)
        np.testing.assert_array_equal([sample_goal(a) for _ in range(10)],
                                      [sample_goal(b) for _ in range(10)])
        self.assertFalse(np.array_equal(sample_goal(a),sample_goal(np.random.default_rng(13))))

    def test_success_only_after_full_horizon_and_all_final_30_steps(self):
        env = object.__new__(DroneEnv)
        env.bridge = FakeBridge()
        env.action_space = spaces.Discrete(len(ACTIONS))
        env.reward_version = 'safe'
        env.reset(seed=7, options={'goal':[0,0,1,0]})
        hold = int(np.square(ACTIONS).sum(1).argmin())
        for step in range(HORIZON-1):
            _,_,terminated,truncated,info = env.step(hold)
            self.assertFalse(terminated or truncated)
            self.assertFalse(info['success'])
        _,_,terminated,truncated,info = env.step(hold)
        self.assertFalse(terminated)
        self.assertTrue(truncated and info['success'])
        env.reset(seed=7, options={'goal':[0,0,1,0]})
        for step in range(HORIZON):
            env.bridge.position[0] = .4 if step == HORIZON-15 else 0
            _,_,_,_,info = env.step(hold)
        self.assertFalse(info['success'])

    def test_failure_is_terminal_and_cost_closes_early_exit_loophole(self):
        safe, terms = reward(5,0,5,0,np.zeros(3),5,True,False)
        unsafe,_ = reward(5,0,5,0,np.zeros(3),5,True,False,'unsafe_no_failure_cost')
        self.assertLess(safe, unsafe-400)
        self.assertLess(terms['failure'], 0)

    def test_ddqn_selects_online_and_evaluates_target(self):
        r, done = torch.tensor([1.,1.]),torch.tensor([0.,1.])
        online,target = torch.tensor([[5.,1.],[5.,1.]]),torch.tensor([[2.,9.],[2.,9.]])
        np.testing.assert_allclose(targets(r,done,online,target,.9,True),[2.8,1])
        np.testing.assert_allclose(targets(r,done,online,target,.9,False),[9.1,1])

    def test_checkpoint_restores_replay_optimizer_and_rng(self):
        torch.set_num_threads(1)
        config = Config(buffer_size=32,batch_size=4,warmup_steps=4,train_every=1,hidden_size=16)
        first = Agent(config,seed=3)
        observation = np.zeros(OBS_SIZE,np.float32)
        for i in range(8):
            first.add(observation,i,float(i),observation,False)
            first.learn()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'resume.pth'
            first.save(path,resume=True)
            second = Agent.load(path,resume=True)
            self.assertEqual(first.steps,second.steps)
            self.assertEqual(first.learn(),second.learn())
            for a,b in zip(first.online.parameters(),second.online.parameters()):
                torch.testing.assert_close(a,b,rtol=0,atol=0)

    def test_evaluation_retries_transport_but_keeps_a_real_policy_failure(self):
        import test as evaluation
        from ros_bridge import DroneTransportError
        class InterruptedEnv:
            def __init__(self):
                self.resets=[]
                self.steps=0
            def reset(self,seed,options):
                self.resets.append((seed,options['goal'].copy()))
                return np.zeros(OBS_SIZE,np.float32),{'goal':options['goal'].tolist()}
            def step(self,action):
                self.steps+=1
                if self.steps==1:
                    raise DroneTransportError('test transport interruption')
                return np.zeros(OBS_SIZE,np.float32),-1.,True,False,dict(
                    success=False,step=1,failure='out_of_bounds',distance=12.,heading_error=0.)
            def close(self):
                pass
        class Policy:
            def act(self,observations,explore):
                return np.array([0])
        env=InterruptedEnv()
        output=io.StringIO()
        with patch.object(evaluation,'DroneEnv',return_value=env), \
             patch.object(evaluation.Agent,'load',return_value=Policy()), \
             patch('sys.argv',['test.py','--model','unused','--episodes','1','--seed','17']), \
             contextlib.redirect_stdout(output):
            evaluation.main()
        result=json.loads(output.getvalue().splitlines()[-1])
        self.assertEqual(result['episodes'],1)
        self.assertEqual(result['success_rate'],0)
        self.assertEqual(result['infrastructure_retry_count'],1)
        self.assertEqual(len(env.resets),2)
        self.assertEqual([s for s,g in env.resets],[17,17])
        np.testing.assert_array_equal(env.resets[0][1],env.resets[1][1])


if __name__ == '__main__':
    unittest.main()
