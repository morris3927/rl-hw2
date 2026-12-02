"""Verify required artifacts, model, report, original source and primary raw scores."""
import ast
import csv
import hashlib
import json
import math
from pathlib import Path
import sys
sys.dont_write_bytecode=True
import numpy as np
from pypdf import PdfReader

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'part2'))
from agent import Agent
from task import sample_goal


def check_evaluation(directory,seed,expected_episodes,trace_dir,expected_success=None):
    rows=list(csv.DictReader((directory/'episodes.csv').open()))
    assert len(rows)==expected_episodes
    assert {int(r['episode']) for r in rows}==set(range(expected_episodes))
    generator=np.random.default_rng(seed)
    goals=[sample_goal(generator) for _ in rows]
    successes=0
    for row in rows:
        index=int(row['episode'])
        path=trace_dir/f'episode_{index:03d}.jsonl'
        records=[json.loads(line) for line in path.read_text().splitlines()]
        reset,steps=records[0]['reset'],records[1:]
        np.testing.assert_allclose(reset['goal'],goals[index],rtol=0,atol=1e-12)
        assert len(steps)==int(row['steps'])
        assert math.isclose(sum(s['reward'] for s in steps),float(row['reward']),abs_tol=1e-6)
        assert min(s['step_wall_seconds'] for s in steps)>=.1
        success=(len(steps)==300 and not steps[-1]['failure'] and
                 all(s['distance']<.3 and abs(s['heading_error'])<math.radians(10) for s in steps[-30:]))
        assert success==(row['success']=='True')
        successes+=success
    if expected_success is not None:
        assert successes==expected_success
    summary=json.loads((directory/'summary.json').read_text())
    assert summary['episodes']==expected_episodes
    assert math.isclose(summary['success_rate'],successes/expected_episodes)
    return dict(episodes=len(rows),successes=successes,seed=seed,raw_trajectories_verified=True)


def main():
    required=['README.md','READING_GUIDE.md','requirements.txt','test.py',
              'HW2_M144020057_report.pdf','part1/fly_straight.py','part1/run_baseline.py',
              'part1/baseline_results.csv','part1/screenshot_02.png','part1/terminal_log.txt',
              'part2/drone_env.py','part2/train.py','part2/test.py','part2/agent.py',
              'part2/config/plugin_params.yaml','figures/training_main.png']
    for name in required: assert (ROOT/name).is_file(),name
    reader=PdfReader(ROOT/'HW2_M144020057_report.pdf')
    assert 4<=len(reader.pages)<=8
    for path in ROOT.rglob('*.py'): ast.parse(path.read_text(),filename=str(path))
    model=ROOT/'part2/models/ddqn_seed3303_step300000.pth'
    model_hash=hashlib.sha256(model.read_bytes()).hexdigest()
    assert model_hash=='f7b543e661671bd93e6ddb4db760c1789a3e43ff7ad7ff073733d06ac8de315f'
    agent=Agent.load(model)
    assert agent.seed==3303 and agent.steps==300000 and agent.config.double_dqn
    original=json.loads((ROOT/'evidence/source-sha256.json').read_text())
    omitted_caches=[]
    for name,value in original.items():
        if '__pycache__' in Path(name).parts:
            omitted_caches.append(name)
            continue
        assert hashlib.sha256((ROOT/'evidence/training_source'/name).read_bytes()).hexdigest()==value,name
    primary=check_evaluation(ROOT/'part2/logs/final_primary',70001,100,
                              ROOT/'part2/logs/final_primary/trajectories',99)
    iron=check_evaluation(ROOT/'evidence/iron_compatibility/evaluation_100',90001,100,
                           ROOT/'evidence/iron_compatibility/evaluation_100')
    iron_matched=check_evaluation(ROOT/'evidence/iron_compatibility/matched_70001',70001,100,
                           ROOT/'evidence/iron_compatibility/matched_70001/trajectories',99)
    iron_smoke=check_evaluation(ROOT/'evidence/iron_compatibility/seed_17_smoke',17,2,
                           ROOT/'evidence/iron_compatibility/seed_17_smoke',2)
    baseline=list(csv.DictReader((ROOT/'part1/baseline_results.csv').open()))
    assert len(baseline)==20 and sum(r['part1_success']=='True' for r in baseline)==20
    audit=json.loads((ROOT/'evidence/reward_audit/summary.json').read_text())
    assert audit['early_exit_exploit_demonstrated'] is True
    for path in ROOT.rglob('*'):
        assert path.name!='.env' and '.ssh' not in path.parts,str(path)
    manifest=ROOT/'MANIFEST.sha256'
    if manifest.exists():
        for line in manifest.read_text().splitlines():
            expected,name=line.split('  ',1)
            assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==expected,name
    result=dict(status='passed',report_pages=len(reader.pages),selected_model_sha256=model_hash,
                original_source_hashes_verified=True,original_source_files_verified=len(original)-len(omitted_caches),
                generated_cache_entries_omitted=len(omitted_caches),part1_episodes=20,primary=primary,iron=iron,
                iron_matched=iron_matched,iron_additional_seed_smoke=iron_smoke,
                notes=['No submission/upload performed','Paper and dataset limitations remain disclosed'])
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
