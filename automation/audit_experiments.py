"""Independently check every published final/sweep aggregate against accepted traces."""
import csv
import json
import math
from pathlib import Path
import sys
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'submission/part2'))
from task import sample_goal,failure_reason,euler,wrap
from assemble_submission import accepted_trace


def main():
    run=ROOT/'experiments/campaign-20261111-113557'
    outputs=[]
    jobs=[(p,70001) for p in (run/'final').iterdir() if p.is_dir()]
    jobs += [(p,70001) for scale in ['0.5','2.0'] for p in (run/'sweep'/scale).iterdir() if p.is_dir()]
    jobs.append((run/'part1/reference_20',40001))
    for directory,seed in jobs:
        baseline=(directory/'baseline_results.csv').exists()
        filename='baseline_results.csv' if baseline else 'episodes.csv'
        rows=list(csv.DictReader((directory/filename).open()))
        count=20 if 'reference_20' in str(directory) else 100
        assert len(rows)==count and {int(r['episode']) for r in rows}==set(range(count))
        rng=np.random.default_rng(seed)
        goals=[sample_goal(rng) for _ in rows]
        successes=0
        for row in rows:
            path=accepted_trace(directory,row)
            data=[json.loads(line) for line in path.read_text().splitlines()]
            goal=np.array(data[0]['reset']['goal'])
            np.testing.assert_allclose(goal,goals[int(row['episode'])],atol=1e-12,rtol=0)
            steps=data[1:]
            for step in steps:
                position=np.array(step['position'])
                distance=np.linalg.norm(goal[:3]-position)
                heading=wrap(goal[3]-euler(step['quaternion'])[2])
                assert math.isclose(distance,step['distance'],abs_tol=1e-10)
                assert math.isclose(heading,step['heading_error'],abs_tol=1e-10)
                assert failure_reason(position,step['quaternion'])==step['failure']
                assert step['step_wall_seconds']>=.1
            success=(len(steps)==300 and not steps[-1]['failure'] and all(
                s['distance']<.3 and abs(s['heading_error'])<math.radians(10) for s in steps[-30:]))
            key='task_a_success' if baseline else 'success'
            assert success==(row[key]=='True')
            successes+=success
        summary=json.loads((directory/'summary.json').read_text())
        assert math.isclose(summary['success_rate'],successes/count)
        outputs.append(dict(dataset=str(directory.relative_to(run)),episodes=count,
                            task_a_successes=successes,goals_geometry_waits_scores_verified=True))
    result=dict(status='passed',datasets=outputs,total_episodes=sum(x['episodes'] for x in outputs))
    (ROOT/'submission/evidence/full_experiment_audit.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
