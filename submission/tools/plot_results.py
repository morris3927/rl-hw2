"""Replot the report figures from the accepted CSV/JSONL files in this ZIP."""
import csv
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]


def read_csv(path):
    with path.open() as file:
        return list(csv.DictReader(file))


def moving(values,window=50):
    x=np.asarray(values,dtype=float)
    sums=np.r_[0,x.cumsum()]
    return np.array([(sums[i+1]-sums[max(0,i+1-window)])/min(i+1,window) for i in range(len(x))])


def main():
    out=ROOT/'figures'
    out.mkdir(exist_ok=True)
    plt.rcParams.update({'font.size':10,'axes.titlesize':11,'legend.fontsize':9})
    grid=np.arange(1000,300001,1000)
    curves={'double':[],'dqn':[]}
    for group in sorted((ROOT/'part2/logs/training').iterdir()):
        rows=read_csv(group/'episodes.csv')
        rows.sort(key=lambda r:int(r['step']))
        steps=[int(r['step']) for r in rows]
        curves[group.name.split('_seed')[0]].append(np.array([
            np.interp(grid,steps,moving([float(r['episode_reward']) for r in rows])),
            np.interp(grid,steps,moving([r['success']=='True' for r in rows]))]))
    fig,axes=plt.subplots(1,2,figsize=(7,3.1))
    for name,color,label in [('double','#2157a5','Double DQN'),('dqn','#c56218','DQN')]:
        values=np.array(curves[name])
        for metric,ax in enumerate(axes):
            ax.plot(grid/1000,values[:,metric].mean(0),color=color,label=label)
            ax.fill_between(grid/1000,values[:,metric].min(0),values[:,metric].max(0),color=color,alpha=.14)
    for ax,title in zip(axes,['Training reward','Exploratory training success']):
        ax.set_title(title); ax.set_xlabel('Collected transitions (thousands)')
        ax.grid(alpha=.25); ax.legend()
    axes[1].set_ylim(0,1.05)
    fig.tight_layout(); fig.savefig(out/'training_main.png',dpi=220); plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(7,2.9))
    for index,color in [(0,'#2157a5'),(70,'#ba342e')]:
        path=ROOT/f'part2/logs/final_primary/trajectories/episode_{index:03d}.jsonl'
        rows=[json.loads(line) for line in path.read_text().splitlines()][1:]
        t=[r['step']*.1 for r in rows]
        axes[0].plot(t,[r['distance'] for r in rows],color=color,label=f'Episode {index}')
        axes[1].plot(t,[np.degrees(r['heading_error']) for r in rows],color=color)
    axes[0].axhline(.3,color='black',linestyle='--',linewidth=.8)
    for limit in [-10,10]: axes[1].axhline(limit,color='black',linestyle='--',linewidth=.8)
    axes[0].set_ylabel('Position error (m)'); axes[1].set_ylabel('Heading error (degrees)')
    axes[0].legend()
    for ax in axes: ax.set_xlabel('Control time (s)'); ax.grid(alpha=.25)
    fig.tight_layout(); fig.savefig(out/'failure_case.png',dpi=220); plt.close(fig)
    sweep=json.loads((ROOT/'evidence/sweep-summary.json').read_text())
    fig,ax=plt.subplots(figsize=(6,4))
    for policy in ['rl','classical']:
        scales=[.5,1.,2.]
        ax.plot(scales,[sweep[str(s)][policy]['success_rate'] for s in scales],marker='o',label=policy)
    ax.set(xlabel='Disturbance amplitude / reference amplitude',ylabel='Task A success rate',ylim=(0,1.05))
    ax.legend(); ax.grid(alpha=.25)
    fig.tight_layout(); fig.savefig(out/'disturbance_sweep.png',dpi=180); plt.close(fig)
    print('Report plots regenerated from packaged experiment data')


if __name__=='__main__':
    main()
