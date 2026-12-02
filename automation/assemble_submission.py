"""Assemble measured evidence and report figures without changing trained weights."""
import csv
import importlib.util
import json
import math
from pathlib import Path
import re
import shutil
import sys
import hashlib
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/'experiments/campaign-20261111-113557'
OUT=ROOT/'submission'


def read_csv(path):
    with path.open() as file:
        return list(csv.DictReader(file))


def localize(path):
    return RUN/str(path).split(RUN.name+'/',1)[1]


def copy(source,destination):
    destination.parent.mkdir(parents=True,exist_ok=True)
    if source.suffix in ('.json','.jsonl','.csv','.txt','.log','.py','.md','.yaml','.sh'):
        text=source.read_text()
        text=re.sub(r'/home/[^/\s"\']+/rl_hw2','<REMOTE_WORKSPACE>',text)
        destination.write_text(text)
    else:
        shutil.copy2(source,destination)


def accepted_trace(directory,row):
    index=int(row['episode'])
    for path in directory.glob(f'worker-*/episode_{index:03d}.jsonl'):
        records=[json.loads(line) for line in path.read_text().splitlines()][1:]
        if len(records)!=int(row['steps']):
            continue
        if math.isclose(sum(r['reward'] for r in records),float(row['reward']),abs_tol=1e-6):
            return path
    raise RuntimeError(f'No accepted raw trace matches {directory}, episode {index}')


def copy_evaluation(source,destination,baseline=False,traces=False):
    filename='baseline_results.csv' if baseline else 'episodes.csv'
    rows=read_csv(source/filename)
    if len({int(r['episode']) for r in rows})!=len(rows):
        raise RuntimeError('Duplicate evaluation indices')
    copy(source/filename,destination/filename)
    copy(source/'summary.json',destination/'summary.json')
    if traces:
        for row in rows:
            trace=accepted_trace(source,row)
            copy(trace,destination/'trajectories'/trace.name)
    return rows


def figures():
    out=OUT/'figures'
    out.mkdir(exist_ok=True)
    plt.rcParams.update({'font.size':10,'axes.titlesize':11,'legend.fontsize':9})
    spec=importlib.util.spec_from_file_location('hw2_postprocess',ROOT/'automation/postprocess.py')
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    records=json.loads((RUN/'model-selection.json').read_text())
    curves={'double':[],'dqn':[]}
    grid=np.arange(1000,300001,1000)
    for record in records:
        latest=localize(record['latest_output'])
        rows=module.lineage_rows(RUN,latest,'episodes.csv')
        rows.sort(key=lambda r:int(r['step']))
        destination=OUT/'part2/logs/training'/f'{record["algorithm"]}_seed{record["seed"]}'
        destination.mkdir(parents=True,exist_ok=True)
        for filename in ['episodes.csv','updates.csv']:
            data=module.lineage_rows(RUN,latest,filename)
            if data:
                with (destination/filename).open('w',newline='') as file:
                    writer=csv.DictWriter(file,fieldnames=list(data[0]))
                    writer.writeheader()
                    writer.writerows(data)
        steps=[int(r['step']) for r in rows]
        values=np.array([np.interp(grid,steps,module.moving([float(r['episode_reward']) for r in rows])),
                         np.interp(grid,steps,module.moving([r['success']=='True' for r in rows]))])
        curves[record['algorithm']].append(values)
    fig,axes=plt.subplots(1,2,figsize=(7,3.1))
    for algorithm,color,label in [('double','#2157a5','Double DQN'),('dqn','#c56218','DQN')]:
        values=np.array(curves[algorithm])
        for metric,ax in enumerate(axes):
            ax.plot(grid/1000,values[:,metric].mean(0),color=color,label=label)
            ax.fill_between(grid/1000,values[:,metric].min(0),values[:,metric].max(0),
                            color=color,alpha=.14)
    for ax,title in zip(axes,['Training reward','Exploratory training success']):
        ax.set_title(title)
        ax.set_xlabel('Collected transitions (thousands)')
        ax.grid(alpha=.25)
        ax.legend()
    axes[1].set_ylim(0,1.05)
    fig.tight_layout()
    fig.savefig(out/'training_main.png',dpi=220)
    plt.close(fig)
    primary=RUN/'final/primary'
    rows=read_csv(primary/'episodes.csv')
    traces={}
    for index in [0,70]:
        row=next(r for r in rows if int(r['episode'])==index)
        path=accepted_trace(primary,row)
        traces[index]=[json.loads(line) for line in path.read_text().splitlines()][1:]
    fig,axes=plt.subplots(1,2,figsize=(7,2.9))
    for index,color in [(0,'#2157a5'),(70,'#ba342e')]:
        data=traces[index]
        t=[r['step']*.1 for r in data]
        axes[0].plot(t,[r['distance'] for r in data],label=f'Episode {index}',color=color)
        axes[1].plot(t,[np.degrees(r['heading_error']) for r in data],color=color)
    axes[0].axhline(.3,color='black',linestyle='--',linewidth=.8)
    axes[1].axhline(10,color='black',linestyle='--',linewidth=.8)
    axes[1].axhline(-10,color='black',linestyle='--',linewidth=.8)
    axes[0].set_ylabel('Position error (m)')
    axes[1].set_ylabel('Heading error (degrees)')
    axes[0].legend()
    for ax in axes:
        ax.set_xlabel('Control time (s)')
        ax.grid(alpha=.25)
    fig.tight_layout()
    fig.savefig(out/'failure_case.png',dpi=220)
    plt.close(fig)
    copy(RUN/'analysis/disturbance_sweep.png',out/'disturbance_sweep.png')
    copy(RUN/'analysis/controller_tuning.png',out/'controller_tuning.png')


def main():
    model=RUN/'selected_model.pth'
    expected='f7b543e661671bd93e6ddb4db760c1789a3e43ff7ad7ff073733d06ac8de315f'
    assert hashlib.sha256(model.read_bytes()).hexdigest()==expected
    copy(model,OUT/'part2/models/ddqn_seed3303_step300000.pth')
    copy_evaluation(RUN/'part1/reference_20',OUT/'part1/reference_20',baseline=True,traces=True)
    copy(RUN/'part1/reference_20/baseline_results.csv',OUT/'part1/baseline_results.csv')
    copy(RUN/'analysis/controller_tuning.csv',OUT/'part1/controller_tuning.csv')
    for case in (RUN/'part1/no_disturbance').glob('case-*'):
        if not case.is_dir():
            continue
        for path in case.iterdir():
            if path.is_file():
                copy(path,OUT/'part1/tuning'/case.name/path.name)
        log=case.with_suffix('.log')
        if log.exists():
            copy(log,OUT/'part1/tuning'/case.name/'terminal_log.txt')
    for i in [1,2,3]:
        copy(RUN/f'part1/gui_evidence_complete/gazebo_{i:02d}.png',OUT/f'part1/screenshot_{i:02d}.png')
    copy(RUN/'part1/gui_evidence_complete/metadata.json',OUT/'part1/screenshot_metadata.json')
    logs=(RUN/'part1/no_disturbance/case-0.log').read_text()
    logs+='\n\nREFERENCE DISTURBANCE: accepted 20-run aggregate\n'
    logs+=(RUN/'part1/reference_20/summary.json').read_text()
    for path in sorted((RUN/'part1/reference_20').glob('worker-*.log')):
        logs+='\n'+path.name+'\n'+path.read_text()
    logs=re.sub(r'/home/[^/\s"\']+/rl_hw2','<REMOTE_WORKSPACE>',logs)
    (OUT/'part1/terminal_log.txt').write_text(logs)
    copy_evaluation(RUN/'final/primary',OUT/'part2/logs/final_primary',traces=True)
    for directory in (RUN/'final').iterdir():
        if directory.is_dir() and directory.name!='primary':
            copy_evaluation(directory,OUT/'part2/logs/comparison'/directory.name,
                            baseline=directory.name=='classical')
    for scale in ['0.5','2.0']:
        for policy in ['rl','classical']:
            copy_evaluation(RUN/f'sweep/{scale}/{policy}',OUT/f'part2/logs/sweep/{scale}/{policy}',
                            baseline=policy=='classical')
    for filename in ['final-summary.json','sweep-summary.json','frozen-selection.json','model-selection.json',
                     'source-sha256.json','campaign.json','events.jsonl']:
        copy(RUN/filename,OUT/'evidence'/filename)
    for path in (RUN/'source').rglob('*'):
        if path.is_file() and '__pycache__' not in path.parts:
            copy(path,OUT/'evidence/training_source'/path.relative_to(RUN/'source'))
    for path in RUN.rglob('*.log'):
        if '/training/' in str(path) or '/final/' in str(path):
            if 'Traceback' in path.read_text(errors='replace'):
                copy(path,OUT/'evidence/infrastructure_failures'/path.relative_to(RUN))
    copy(RUN/'analysis/reward_audit.json',OUT/'evidence/reward_audit/summary.json')
    for name in ['audit_hover','audit_descend']:
        for path in (RUN/'reward_audit'/name).iterdir():
            if path.is_file():
                copy(path,OUT/'evidence/reward_audit'/name/path.name)
    records=json.loads((RUN/'model-selection.json').read_text())
    for record in records:
        label=f'{record["algorithm"]}_seed{record["seed"]}'
        copy(localize(record['best']['model']),OUT/'part2/models/ablation'/f'{label}_step300000.pth')
        for candidate in record['candidates']:
            output=localize(candidate['output'])
            stem=OUT/'part2/logs/training'/label/f'stage_{candidate["steps"]}'
            copy(output/'config.json',stem/'config.json')
            copy(output.with_suffix('.log'),stem/'terminal_log.txt')
            copy_evaluation(output.parent/'validation',stem/'validation')
    figures()
    print('Assembled experiment evidence and report figures:',OUT)


if __name__=='__main__':
    main()
