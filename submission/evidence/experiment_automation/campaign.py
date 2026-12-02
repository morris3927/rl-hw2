"""Unattended HW2 experiments. Run with system Python; children use private Conda.

Does not submit anything or send messages. Every output folder is new, every model
choice uses validation only, and final test results never trigger further training.
"""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import time
import traceback


class Campaign:
    def __init__(self, root, configuration):
        self.root = root
        self.config = configuration
        self.run = root/'runs'/time.strftime('campaign-%Y%m%d-%H%M%S')
        self.run.mkdir(parents=True)
        self.source = self.run/'source'
        shutil.copytree(root/'submission', self.source)
        shutil.copytree(root/'tools', self.run/'automation',
                        ignore=shutil.ignore_patterns('__pycache__'))
        self.tools = self.run/'automation'
        self.source_hashes = {str(p.relative_to(self.source)):hashlib.sha256(p.read_bytes()).hexdigest()
                              for p in self.source.rglob('*') if p.is_file()}
        (self.run/'source-sha256.json').write_text(json.dumps(self.source_hashes,indent=2)+'\n')
        self.sims = []
        self.active = []
        self.handles = []
        self.records = []
        self.started = time.time()
        self.stage = 'initializing'
        self.current_log = None
        (self.run/'campaign.json').write_text(json.dumps(configuration,indent=2)+'\n')
        (root/'latest_campaign.txt').write_text(str(self.run)+'\n')
        (self.run/'pid').write_text(str(os.getpid())+'\n')
        self.write_status()

    def event(self, kind, **details):
        record = dict(time=time.strftime('%Y-%m-%dT%H:%M:%S%z'),kind=kind,**details)
        with (self.run/'events.jsonl').open('a') as file:
            file.write(json.dumps(record,default=str)+'\n')
        print(json.dumps(record,default=str),flush=True)

    def write_status(self, **extra):
        value = dict(stage=self.stage,updated_at=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
                     elapsed_hours=(time.time()-self.started)/3600,
                     pid=os.getpid(),directory=str(self.run),current_log=str(self.current_log),
                     completed_models=self.records,**extra)
        path = self.run/'status.json'
        temporary = path.with_suffix('.tmp')
        temporary.write_text(json.dumps(value,default=str,indent=2)+'\n')
        temporary.replace(path)

    def check(self):
        if (self.run/'STOP').exists():
            raise KeyboardInterrupt('STOP file requested')
        free_gb = shutil.disk_usage(self.root).free/1024**3
        if free_gb < self.config['minimum_free_disk_gb']:
            raise RuntimeError(f'Free disk {free_gb:.1f} GiB is below reserve')
        for process in self.sims:
            if process.poll() is not None:
                raise RuntimeError(f'Simulator exited unexpectedly with {process.returncode}')
        self.write_status(free_disk_gb=round(free_gb,1))

    def command(self, arguments, instance=0):
        env = dict(os.environ,HW2_INSTANCE=str(instance),PYTHONUNBUFFERED='1',
                   CUBLAS_WORKSPACE_CONFIG=':4096:8',MPLBACKEND='Agg')
        return ['bash',str(self.tools/'run_python.sh'),*map(str,arguments)],env

    def run_command(self, arguments, log, instance=0, timeout=172800):
        command,env = self.command(arguments,instance)
        log.parent.mkdir(parents=True,exist_ok=True)
        self.current_log = log
        self.event('command_started',command=command,instance=instance,log=log)
        with log.open('w') as file:
            process = subprocess.Popen(command,env=env,stdout=file,stderr=subprocess.STDOUT,
                                       start_new_session=True)
            self.active.append(process)
            deadline = time.monotonic()+timeout
            try:
                while process.poll() is None:
                    self.check()
                    if time.monotonic() > deadline:
                        raise TimeoutError(f'Command exceeded budget: {log}')
                    time.sleep(5)
                if process.returncode:
                    raise RuntimeError(f'Command failed ({process.returncode}): {log}')
            finally:
                self.stop_process(process)
                self.active.remove(process)
        self.event('command_completed',log=log)

    @staticmethod
    def stop_process(process):
        if process.poll() is None:
            try:
                os.killpg(process.pid,signal.SIGINT)
                process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid,signal.SIGKILL)
                process.wait()
            except ProcessLookupError:
                pass

    def start_pool(self, scale):
        self.stop_pool()
        subprocess.run(['/usr/bin/python3',str(self.tools/'set_disturbance.py'),
                        '--scale',str(scale)],check=True)
        self.event('disturbance_selected',scale=scale,small_noise=.05*scale,
                   drift_noise=.1*scale,drift_time=5)
        for instance in range(self.config['environments']):
            with socket.socket() as probe:
                probe.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
                probe.bind(('127.0.0.1',11450+instance))
            env = dict(os.environ,HW2_INSTANCE=str(instance))
            log = self.run/f'simulator-scale-{scale}-instance-{instance}-{time.time_ns()}.log'
            file = log.open('w')
            self.handles.append(file)
            process = subprocess.Popen(['bash',str(self.tools/'launch_native.sh')],env=env,
                                       stdout=file,stderr=subprocess.STDOUT,start_new_session=True)
            self.sims.append(process)

    def stop_pool(self):
        for process in self.sims:
            self.stop_process(process)
        self.sims.clear()
        for file in self.handles:
            file.close()
        self.handles.clear()

    def run_jobs(self, jobs):
        """Independent jobs in separate domains; retry failed jobs in fresh folders."""
        entries = []
        for instance,arguments,output in jobs:
            output.parent.mkdir(parents=True,exist_ok=True)
            command,env = self.command([*arguments,'--output',output],instance)
            log = output.with_suffix('.log')
            file = log.open('w')
            process = subprocess.Popen(command,env=env,stdout=file,stderr=subprocess.STDOUT,
                                       start_new_session=True)
            entries.append((process,file,instance,arguments,output))
            self.active.append(process)
        try:
            deadline = time.monotonic()+1800
            while any(p.poll() is None for p,*_ in entries):
                self.check()
                if time.monotonic() > deadline:
                    raise TimeoutError('Parallel evaluation exceeded 30 minutes')
                time.sleep(5)
            outputs = []
            for process,file,instance,arguments,output in entries:
                file.close()
                if process.returncode:
                    self.event('evaluation_retry',output=output,returncode=process.returncode)
                    for attempt in range(1,self.config['maximum_retries']+1):
                        retry = output.with_name(output.name+f'-retry{attempt}')
                        try:
                            self.run_command([*arguments,'--output',retry],retry.with_suffix('.log'),
                                             instance=instance,timeout=1800)
                            output = retry
                            break
                        except RuntimeError:
                            if attempt == self.config['maximum_retries']:
                                raise
                outputs.append(output)
            return outputs
        finally:
            for process,file,*_ in entries:
                self.stop_process(process)
                file.close()
                if process in self.active:
                    self.active.remove(process)

    def aggregate(self, outputs, destination, baseline=False):
        filename = 'baseline_results.csv' if baseline else 'episodes.csv'
        rows = []
        for output in outputs:
            with (output/filename).open() as file:
                rows.extend(csv.DictReader(file))
        rows.sort(key=lambda row:int(row['episode']))
        if len({int(row['episode']) for row in rows}) != len(rows):
            raise RuntimeError('Duplicate episode indices in aggregate')
        destination.mkdir(parents=True,exist_ok=True)
        with (destination/filename).open('w',newline='') as file:
            writer = csv.DictWriter(file,fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        success_key = 'task_a_success' if baseline else 'success'
        summary = dict(episodes=len(rows),success_rate=sum(r[success_key]=='True' for r in rows)/len(rows),
                       mean_episode_reward=sum(float(r['reward']) for r in rows)/len(rows))
        if baseline:
            summary['part1_success_rate'] = sum(r['part1_success']=='True' for r in rows)/len(rows)
        (destination/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
        return summary

    def evaluate(self, model, destination, seed, episodes, baseline=False, controller=None):
        script = self.source/('part1/run_baseline.py' if baseline else 'part2/test.py')
        jobs = []
        for instance in range(min(episodes,self.config['environments'])):
            indices = list(range(instance,episodes,self.config['environments']))
            arguments = [script,'--seed',seed,'--episodes',episodes,'--indices',*indices]
            if not baseline:
                arguments += ['--trace-episodes',-1]
                arguments += ['--controller',controller] if controller else ['--model',model]
            jobs.append((instance,arguments,destination/f'worker-{instance}'))
        summary = self.aggregate(self.run_jobs(jobs),destination,baseline)
        if summary['episodes'] != episodes:
            raise RuntimeError('Evaluation episode count differs from requested protocol')
        self.event('evaluation_completed',destination=destination,**summary)
        return summary

    def train(self, algorithm, seed, steps, destination, resume=None):
        for attempt in range(self.config['maximum_retries']+1):
            output = destination/f'attempt-{attempt}'
            arguments = [self.source/'part2/train.py','--steps',steps,'--envs',self.config['environments'],
                         '--seed',seed,'--device',self.config['device'],'--algorithm',algorithm,
                         '--checkpoint-every',self.config['checkpoint_every'],'--output',output]
            if resume:
                arguments += ['--resume',resume]
            try:
                self.run_command(arguments,output.with_suffix('.log'))
                return output/'models/final.pth',output/'models/resume.pth',output
            except RuntimeError as error:
                self.event('training_retry',algorithm=algorithm,seed=seed,steps=steps,
                           attempt=attempt,error=str(error))
                checkpoint = output/'models/resume.pth'
                if checkpoint.exists():
                    resume = checkpoint
                if attempt == self.config['maximum_retries']:
                    raise

    def execute(self):
        self.stage = 'unit_tests'
        self.run_command([self.source/'part2/test_core.py'],self.run/'core-tests.log')
        self.stage = 'part1_no_disturbance_and_tuning'
        self.start_pool(0)
        points = [[5,3,2,0],[-2,4,1.5,0],[0,0,3,0],[6,-3,2,0],
                  [5,3,2,0],[5,3,2,0],[0,0,1.5,0],[0,0,1.5,0]]
        parameters = [(.5,1),(.5,1),(.5,1),(.5,1),(.15,.5),(4,2),(6,2),(12,3)]
        jobs = []
        for i,(point,(kp,speed)) in enumerate(zip(points,parameters)):
            args = [self.source/'part1/run_baseline.py','--episodes',1,'--seed',31001+i,
                    '--goal',*point,'--kp',kp,'--max-speed',speed]
            jobs.append((i,args,self.run/'part1/no_disturbance'/f'case-{i}'))
        self.run_jobs(jobs)
        self.stage = 'part1_reference_20'
        self.start_pool(1)
        self.evaluate(None,self.run/'part1/reference_20',self.config['part1_seed'],
                      self.config['part1_episodes'],baseline=True)
        self.stage = 'reward_hacking_audit'
        audit = []
        for i,controller in enumerate(['audit_hover','audit_descend']):
            args = [self.source/'part1/run_baseline.py','--episodes',1,'--seed',51001,
                    '--goal',5,5,3,180,'--controller',controller]
            audit.append((i,args,self.run/'reward_audit'/controller))
        self.run_jobs(audit)
        self.stage = 'collector_and_checkpoint_smoke'
        self.train('double',9901,512,self.run/'startup_smoke')
        self.stage = 'action_set_feasibility'
        self.evaluate(None,self.run/'diagnostics/discrete_pd',self.config['validation_seed'],
                      self.config['validation_episodes'],controller='discrete_pd')
        for seed in self.config['training_seeds']:
            for algorithm in self.config['algorithms']:
                resume = None
                candidates = []
                last_output = None
                for steps in self.config['matched_training_steps']:
                    self.stage = f'train_{algorithm}_seed_{seed}_to_{steps}'
                    group = self.run/'training'/f'{algorithm}-seed-{seed}'/f'step-{steps}'
                    model,resume,last_output = self.train(algorithm,seed,steps,group,resume)
                    self.stage = f'validate_{algorithm}_seed_{seed}_at_{steps}'
                    summary = self.evaluate(model,group/'validation',self.config['validation_seed'],
                                            self.config['validation_episodes'])
                    candidates.append(dict(model=str(model),resume=str(resume),steps=steps,
                                           output=str(last_output),validation=summary))
                best = max(candidates,key=lambda c:(c['validation']['success_rate'],
                                                    c['validation']['mean_episode_reward']))
                record = dict(algorithm=algorithm,seed=seed,best=best,candidates=candidates,
                              latest_resume=str(resume),latest_output=str(last_output))
                self.records.append(record)
                (self.run/'model-selection.json').write_text(json.dumps(self.records,indent=2)+'\n')
        doubles = [r for r in self.records if r['algorithm']=='double']
        selected = max(doubles,key=lambda r:(r['best']['validation']['success_rate'],
                                            r['best']['validation']['mean_episode_reward']))
        extended = dict(selected)
        extended['candidates'] = list(selected['candidates'])
        extended['best'] = dict(selected['best'])
        for steps in self.config['extension_steps']:
            if extended['best']['validation']['success_rate'] >= self.config['extension_min_success']:
                break
            self.stage = f'extend_selected_double_seed_{selected["seed"]}_to_{steps}'
            group = self.run/'training'/f'double-seed-{selected["seed"]}-extended'/f'step-{steps}'
            model,resume,output = self.train('double',selected['seed'],steps,group,
                                           Path(extended['latest_resume']))
            summary = self.evaluate(model,group/'validation',self.config['validation_seed'],
                                    self.config['validation_episodes'])
            candidate = dict(model=str(model),resume=str(resume),steps=steps,
                             output=str(output),validation=summary)
            extended['candidates'].append(candidate)
            extended['latest_resume'] = str(resume)
            if (summary['success_rate'],summary['mean_episode_reward']) > (
                    extended['best']['validation']['success_rate'],
                    extended['best']['validation']['mean_episode_reward']):
                extended['best'] = candidate
        # Freeze all choices before touching held-out final evaluation targets.
        selection = dict(primary=extended,matched_budget_models=self.records,
                         selection_basis='validation only; final results do not change models')
        (self.run/'frozen-selection.json').write_text(json.dumps(selection,indent=2)+'\n')
        self.stage = 'held_out_final_evaluation'
        final = {}
        for record in self.records:
            label = f'{record["algorithm"]}-seed-{record["seed"]}'
            final[label] = self.evaluate(record['best']['model'],self.run/'final'/label,
                                        self.config['final_seed'],self.config['final_episodes'])
        final['primary'] = self.evaluate(extended['best']['model'],self.run/'final/primary',
                                         self.config['final_seed'],self.config['final_episodes'])
        final['classical'] = self.evaluate(None,self.run/'final/classical',self.config['final_seed'],
                                           self.config['final_episodes'],baseline=True)
        final['discrete_pd'] = self.evaluate(None,self.run/'final/discrete_pd',self.config['final_seed'],
                                             self.config['final_episodes'],controller='discrete_pd')
        (self.run/'final-summary.json').write_text(json.dumps(final,indent=2)+'\n')
        sweep = {'1.0':dict(rl=final['primary'],classical=final['classical'])}
        for scale in [.5,2.0]:
            self.stage = f'disturbance_sweep_scale_{scale}'
            self.start_pool(scale)
            rl = self.evaluate(extended['best']['model'],self.run/f'sweep/{scale}/rl',
                               self.config['final_seed'],self.config['final_episodes'])
            classical = self.evaluate(None,self.run/f'sweep/{scale}/classical',
                                      self.config['final_seed'],self.config['final_episodes'],baseline=True)
            sweep[str(scale)] = dict(rl=rl,classical=classical)
        (self.run/'sweep-summary.json').write_text(json.dumps(sweep,indent=2)+'\n')
        primary = self.run/'selected_model.pth'
        shutil.copy2(extended['best']['model'],primary)
        self.stage = 'completed_experiments'
        self.write_status(selected_model=str(primary),
                          pending=['literature review','report review','submission ZIP audit'])
        self.event('campaign_completed',selected_model=primary)

    def close(self):
        for process in list(self.active):
            self.stop_process(process)
        self.stop_pool()
        # Keep the workspace's next launch at the required reference profile.
        subprocess.run(['/usr/bin/python3',str(self.tools/'set_disturbance.py'),'--scale','1'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path.home()/'rl_hw2')
    parser.add_argument('--config',type=Path)
    args = parser.parse_args()
    path = args.config or args.root/'tools/campaign.json'
    campaign = Campaign(args.root,json.loads(path.read_text()))
    def stop(signum,frame):
        raise KeyboardInterrupt(f'Signal {signum}')
    signal.signal(signal.SIGTERM,stop)
    signal.signal(signal.SIGINT,stop)
    try:
        campaign.execute()
    except BaseException as error:
        campaign.stage = 'stopped' if isinstance(error,KeyboardInterrupt) else 'failed'
        campaign.write_status(error=str(error),traceback=traceback.format_exc())
        campaign.event('campaign_stopped',error=str(error))
        raise
    finally:
        campaign.close()


if __name__ == '__main__':
    main()
