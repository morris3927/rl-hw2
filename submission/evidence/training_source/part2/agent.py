"""Double DQN with uniform replay and complete resumable checkpoints."""
from dataclasses import asdict, dataclass
import random
import numpy as np
import torch
from torch import nn
from task import ACTIONS, OBS_SIZE, GAMMA


@dataclass
class Config:
    learning_rate: float = 3e-4
    gamma: float = GAMMA
    batch_size: int = 256
    buffer_size: int = 200_000
    warmup_steps: int = 2_000
    train_every: int = 4
    target_every: int = 1_000
    epsilon_steps: int = 60_000
    epsilon_min: float = 0.05
    hidden_size: int = 256
    double_dqn: bool = True


class QNetwork(nn.Module):
    def __init__(self, hidden_size):
        super().__init__()
        self.layers = nn.Sequential(nn.Linear(OBS_SIZE, hidden_size), nn.ReLU(),
                                    nn.Linear(hidden_size, hidden_size), nn.ReLU(),
                                    nn.Linear(hidden_size, len(ACTIONS)))

    def forward(self, observation):
        return self.layers(observation)


def targets(rewards, done, next_online, next_target, gamma, double_dqn=True):
    if double_dqn:
        next_value = next_target.gather(1, next_online.argmax(1, keepdim=True)).squeeze(1)
    else:
        next_value = next_target.max(1).values
    return rewards + gamma * (1-done) * next_value


class Agent:
    def __init__(self, config=None, seed=1101, device='cpu', replay=True):
        self.config = config or Config()
        self.seed = seed
        random.seed(seed)
        np.random.seed(seed)
        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)
        self.rng = np.random.default_rng(seed)
        self.device = torch.device(device)
        self.online = QNetwork(self.config.hidden_size).to(self.device)
        self.target = QNetwork(self.config.hidden_size).to(self.device)
        self.target.load_state_dict(self.online.state_dict())
        self.target.requires_grad_(False)
        self.optimizer = torch.optim.Adam(self.online.parameters(), lr=self.config.learning_rate)
        self.steps = self.updates = self.size = self.position = 0
        self.replay = None
        if replay:
            n = self.config.buffer_size
            self.replay = {
                'observations': np.empty((n, OBS_SIZE), np.float32),
                'next_observations': np.empty((n, OBS_SIZE), np.float32),
                'actions': np.empty(n, np.int64), 'rewards': np.empty(n, np.float32),
                'done': np.empty(n, np.float32),
            }

    @property
    def epsilon(self):
        fraction = min(1, self.steps/self.config.epsilon_steps)
        return 1 + fraction*(self.config.epsilon_min-1)

    def act(self, observations, explore=True):
        observations = np.asarray(observations, dtype=np.float32).reshape(-1, OBS_SIZE)
        with torch.no_grad():
            q = self.online(torch.as_tensor(observations, device=self.device))
            actions = q.argmax(1).cpu().numpy()
        if explore:
            mask = self.rng.random(len(actions)) < self.epsilon
            actions[mask] = self.rng.integers(len(ACTIONS), size=mask.sum())
        return actions

    def add(self, observation, action, value, next_observation, done):
        for name, item in [('observations', observation), ('actions', action), ('rewards', value),
                           ('next_observations', next_observation), ('done', done)]:
            self.replay[name][self.position] = item
        self.position = (self.position+1) % self.config.buffer_size
        self.size = min(self.size+1, self.config.buffer_size)
        self.steps += 1

    def learn(self):
        c = self.config
        if self.size < max(c.warmup_steps, c.batch_size) or self.steps % c.train_every:
            return None
        indices = self.rng.choice(self.size, c.batch_size, replace=False)
        data = {key: torch.as_tensor(value[indices], device=self.device)
                for key, value in self.replay.items()}
        q = self.online(data['observations']).gather(1, data['actions'][:, None]).squeeze(1)
        with torch.no_grad():
            expected = targets(data['rewards'], data['done'], self.online(data['next_observations']),
                               self.target(data['next_observations']), c.gamma, c.double_dqn)
        loss = nn.functional.smooth_l1_loss(q, expected)
        self.optimizer.zero_grad(set_to_none=True)
        loss.backward()
        nn.utils.clip_grad_norm_(self.online.parameters(), 10)
        self.optimizer.step()
        self.updates += 1
        if self.updates % c.target_every == 0:
            self.target.load_state_dict(self.online.state_dict())
        return {'loss': float(loss.item()), 'mean_q': float(q.detach().mean().item()),
                'mean_target': float(expected.mean().item())}

    def save(self, path, resume=False, extra=None):
        checkpoint = {'config': asdict(self.config), 'seed': self.seed, 'steps': self.steps,
                      'updates': self.updates, 'weights': self.online.state_dict(),
                      'actions': torch.from_numpy(ACTIONS.copy()), 'obs_size': OBS_SIZE,
                      'extra': extra or {}}
        if resume:
            checkpoint.update(target=self.target.state_dict(), optimizer=self.optimizer.state_dict(),
                              size=self.size, position=self.position,
                              rng=self.rng.bit_generator.state, torch_rng=torch.get_rng_state(),
                              cuda_rng=torch.cuda.get_rng_state_all() if torch.cuda.is_available() else [],
                              replay={k: torch.from_numpy(v[:self.size].copy())
                                      for k, v in self.replay.items()})
        temporary = path.with_suffix(path.suffix+'.tmp')
        torch.save(checkpoint, temporary)
        temporary.replace(path)

    @classmethod
    def load(cls, path, device='cpu', resume=False):
        data = torch.load(path, map_location='cpu', weights_only=True)
        if data['obs_size'] != OBS_SIZE or not np.array_equal(data['actions'].numpy(), ACTIONS):
            raise ValueError('Checkpoint action or observation specification differs from this code')
        agent = cls(Config(**data['config']), seed=data['seed'], device=device, replay=resume)
        agent.online.load_state_dict(data['weights'])
        agent.target.load_state_dict(data.get('target', data['weights']))
        agent.steps, agent.updates = data['steps'], data['updates']
        if resume:
            agent.optimizer.load_state_dict(data['optimizer'])
            agent.size, agent.position = data['size'], data['position']
            for key in agent.replay:
                agent.replay[key][:agent.size] = data['replay'][key].numpy()
            agent.rng.bit_generator.state = data['rng']
            torch.set_rng_state(data['torch_rng'])
            if torch.cuda.is_available() and data['cuda_rng']:
                torch.cuda.set_rng_state_all(data['cuda_rng'])
        return agent
