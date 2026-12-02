"""Create plots/tables from existing CSV/JSONL records; never changes model choices."""
import argparse
import csv
import json
import math
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def read_csv(path):
    with path.open() as file:
        return list(csv.DictReader(file))


def moving(values, window=50):
    values = np.asarray(values,dtype=float)
    cumulative = np.r_[0,values.cumsum()]
    return np.array([(cumulative[i+1]-cumulative[max(0,i+1-window)])/
                     min(i+1,window) for i in range(len(values))])


def lineage_rows(root, latest, filename, cutoff=float('inf')):
    """Exclude the discarded tail of an interrupted run after its last checkpoint."""
    configuration = json.loads((latest/'config.json').read_text())
    rows = []
    if configuration.get('resume'):
        import torch
        remote = str(configuration['resume'])
        marker = root.name+'/'
        checkpoint = root/remote.split(marker,1)[1] if marker in remote else Path(remote)
        state = torch.load(checkpoint,map_location='cpu',weights_only=True)
        resumed_step = int(state['steps'])
        del state
        rows += lineage_rows(root,checkpoint.parent.parent,filename,min(cutoff,resumed_step))
    path = latest/filename
    if path.exists():
        rows += [r for r in read_csv(path) if r.get('step') and int(r['step']) <= cutoff]
    return rows


def training_plots(root, output):
    if not (root/'training').exists():
        return
    fig,axes = plt.subplots(2,2,figsize=(13,9))
    plotted = False
    for group in sorted((root/'training').iterdir()):
        attempts = [p.parent for p in group.glob('step-*/attempt-*/config.json')]
        if not attempts:
            continue
        latest = max(attempts,key=lambda p:(int(p.parent.name.split('-')[-1]),
                                           int(p.name.split('-')[-1])))
        episodes = lineage_rows(root,latest,'episodes.csv')
        updates = lineage_rows(root,latest,'updates.csv')
        episodes.sort(key=lambda r:int(r['step']))
        updates.sort(key=lambda r:int(r['step']))
        if episodes:
            steps = [int(r['step']) for r in episodes]
            axes[0,0].plot(steps,moving([float(r['episode_reward']) for r in episodes]),label=group.name)
            axes[0,1].plot(steps,moving([r['success']=='True' for r in episodes]),label=group.name)
            plotted = True
        if updates:
            steps = [int(r['step']) for r in updates]
            axes[1,0].plot(steps,[float(r['loss']) for r in updates],label=group.name)
            axes[1,1].plot(steps,[float(r['mean_q']) for r in updates],label=group.name)
    for ax,title in zip(axes.flat,['Training reward (50-episode moving mean)',
                                   'Exploratory training success (50-episode mean)',
                                   'Mean Huber loss per logging interval',
                                   'Mean Q of sampled replay actions']):
        ax.set_title(title)
        ax.set_xlabel('Collected transitions')
        ax.grid(alpha=.25)
        if plotted:
            ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(output/'training_curves.png',dpi=180)
    plt.close(fig)


def part1_plots(root, output):
    fig,axes = plt.subplots(1,2,figsize=(12,4.5))
    rows = []
    for group in sorted((root/'part1/no_disturbance').glob('case-*')):
        if not (group/'baseline_results.csv').exists():
            continue
        config = json.loads((group/'config.json').read_text())
        result = read_csv(group/'baseline_results.csv')[-1]
        trace = []
        with (group/'episode_000.jsonl').open() as file:
            first = json.loads(next(file))['reset']
            trace = [json.loads(line) for line in file]
        if not trace:
            continue
        goal = np.asarray(first['goal'][:3])
        initial = np.asarray(first['reset']['takeoff_position'])
        direction = goal-initial
        direction /= max(np.linalg.norm(direction),1e-9)
        positions = np.asarray([r['position'] for r in trace])
        projection = (goal-positions) @ direction
        label = f'{group.name}: Kp={config["kp"]}, vmax={config["max_speed"]}'
        axes[0].plot([r['elapsed_wall_seconds'] for r in trace],
                     [r['distance'] for r in trace],label=label)
        axes[1].plot([r['elapsed_wall_seconds'] for r in trace],projection,label=label)
        rows.append(dict(case=group.name,kp=config['kp'],max_speed=config['max_speed'],
                         target=json.dumps(first['goal']),
                         part1_success=result['part1_success'],time_to_hold=result['time_to_hold'],
                         overshoot_along_approach_m=max(0.,float(-projection.min())),
                         final_distance=result['final_distance'],failure=result['failure']))
    if rows:
        with (output/'controller_tuning.csv').open('w',newline='') as file:
            writer = csv.DictWriter(file,fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        axes[0].axhline(.3,color='black',linestyle='--',linewidth=1)
        axes[1].axhline(0,color='black',linestyle='--',linewidth=1)
        axes[0].set_ylabel('Position error (m)')
        axes[1].set_ylabel('Signed error along initial approach (m)')
        for ax in axes:
            ax.set_xlabel('Elapsed episode time (s)')
            ax.grid(alpha=.25)
            ax.legend(fontsize=6)
        fig.tight_layout()
        fig.savefig(output/'controller_tuning.png',dpi=180)
    plt.close(fig)


def summaries(root, output):
    audit = {}
    for controller in ['audit_hover','audit_descend']:
        path = root/'reward_audit'/controller/'baseline_results.csv'
        if path.exists():
            row = read_csv(path)[0]
            audit[controller] = {key:row[key] for key in
                                ['steps','failure','reward','unsafe_no_failure_cost_reward']}
            discounted_safe = discounted_unsafe = 0.0
            with (path.parent/'episode_000.jsonl').open() as file:
                next(file)
                for index,line in enumerate(file):
                    step = json.loads(line)
                    discounted_safe += .99**index*step['reward']
                    discounted_unsafe += .99**index*(step['reward']-step['reward_terms']['failure'])
            audit[controller].update(discounted_safe_return=discounted_safe,
                                     discounted_unsafe_return=discounted_unsafe)
    if len(audit)==2:
        hover,descend = audit['audit_hover'],audit['audit_descend']
        audit['early_exit_exploit_demonstrated'] = (
            descend['discounted_unsafe_return'] > hover['discounted_unsafe_return']
            and descend['discounted_safe_return'] < hover['discounted_safe_return'])
        audit['comparison_objective'] = 'Discounted return with gamma=0.99, matching the DQN objective'
        audit['undiscounted_caveat'] = ('Raw episode sums remain separately recorded. The absorbing '
            'failure cost is discounted; it does not guarantee lower undiscounted return for every exit.')
        audit['interpretation'] = 'Scripted adversarial reward probe, not a claim that DQN learned it'
        (output/'reward_audit.json').write_text(json.dumps(audit,indent=2)+'\n')
    final_path = root/'final-summary.json'
    if final_path.exists():
        records = json.loads(final_path.read_text())
        fig,ax = plt.subplots(figsize=(11,4.5))
        names = list(records)
        ax.bar(names,[records[n]['success_rate'] for n in names])
        ax.axhline(.7,color='black',linestyle='--',label='70% model-score threshold')
        ax.set_ylim(0,1.05)
        ax.set_ylabel('Held-out Task A success rate')
        ax.tick_params(axis='x',labelrotation=35)
        ax.legend()
        fig.tight_layout()
        fig.savefig(output/'final_comparison.png',dpi=180)
        plt.close(fig)
        rows = [dict(model=name,**value) for name,value in records.items()]
        with (output/'final_comparison.csv').open('w',newline='') as file:
            fieldnames = list(dict.fromkeys(key for row in rows for key in row))
            writer = csv.DictWriter(file,fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
    sweep_path = root/'sweep-summary.json'
    if sweep_path.exists():
        sweep = json.loads(sweep_path.read_text())
        x = sorted(map(float,sweep))
        fig,ax = plt.subplots(figsize=(6,4))
        for policy in ['rl','classical']:
            ax.plot(x,[sweep[str(v)][policy]['success_rate'] for v in x],marker='o',label=policy)
        ax.set(xlabel='Disturbance amplitude / reference amplitude',ylabel='Task A success rate',ylim=(0,1.05))
        ax.legend()
        ax.grid(alpha=.25)
        fig.tight_layout()
        fig.savefig(output/'disturbance_sweep.png',dpi=180)
        plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',type=Path,required=True)
    args = parser.parse_args()
    output = args.run/'analysis'
    output.mkdir(exist_ok=True)
    training_plots(args.run,output)
    part1_plots(args.run,output)
    summaries(args.run,output)
    (output/'README.md').write_text(
        '# Generated experiment analysis\n\n'
        'All figures and tables come from this run’s raw records. Training success '
        'uses exploration and must not be substituted for held-out greedy evaluation.\n\n'
        'The reward audit compares scripted adversarial probes. It does not show a learned exploit.\n\n'
        'Literature review, personal interpretation, GUI evidence and submission report '
        'still require separate completion/review.\n')


if __name__ == '__main__':
    main()
