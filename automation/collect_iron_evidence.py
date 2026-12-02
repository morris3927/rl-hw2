"""Build portable Iron evidence from previously recovered, completed validation runs."""
import json
from pathlib import Path
import re
import shutil

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'experiments/iron_compatibility'
OUT=ROOT/'submission/evidence/iron_compatibility'


def copy(source,destination):
    destination.parent.mkdir(parents=True,exist_ok=True)
    if source.suffix in ['.log','.json','.jsonl','.csv','.txt','.sh','.iron']:
        value=source.read_text()
        value=re.sub(r'/home/[^/\s"\']+/rl_hw2','<REMOTE_WORKSPACE>',value)
        value=value.replace('192.168.1.6','<HOST_IP>')
        destination.write_text(value)
    else:
        shutil.copy2(source,destination)


def main():
    completed=json.loads((SOURCE/'results/evaluation_100/summary.json').read_text())
    assert completed['episodes']==100
    seed_check=json.loads((SOURCE/'results/seed_17_smoke/summary.json').read_text())
    assert seed_check['episodes']==2 and seed_check['seed']==17
    for path in (SOURCE/'results').rglob('*'):
        if path.is_file():
            copy(path,OUT/path.relative_to(SOURCE/'results'))
    matched=SOURCE/'matched_results'
    assert json.loads((matched/'summary.json').read_text())['episodes']==100
    for filename in ['summary.json','episodes.csv']:
        copy(matched/filename,OUT/'matched_70001'/filename)
    for path in matched.glob('worker-*/episode_*.jsonl'):
        if '.attempt_' not in path.name:
            copy(path,OUT/'matched_70001/trajectories'/path.name)
    for path in matched.glob('worker-*.log'):
        copy(path,OUT/'matched_70001'/path.name)
    for name in ['Containerfile.iron','verify_iron.sh','verify_iron_matched.sh','image-build.log',
                 'image-provenance.txt']:
        if (SOURCE/name).exists():
            copy(SOURCE/name,OUT/name)
    for case in ['invalid_missing_world_results','invalid_model_path_results']:
        for name in ['simulator.log','evaluation.log']:
            path=SOURCE/case/name
            if path.exists():
                copy(path,OUT/'setup_diagnostics'/case/name)
    notes=dict(valid_evaluation=completed,matched_target_evaluation=json.loads((matched/'summary.json').read_text()),
               second_seed_smoke=seed_check,
               excluded_setup_checks=['missing gazebo_ros/worlds/empty.world',
                                      'missing ground_plane/sun model search path'],
               explanation='These startup diagnostics had no valid ground plane and are not task evaluations. '
               'No model weights or policy/reward were adjusted in response. Corrected world XML matches '
               'the original obstacle-free sun/ground-plane world. Normal policy failures in valid runs remain counted.')
    (OUT/'validation_notes.json').write_text(json.dumps(notes,indent=2)+'\n')
    print('Completed Iron evidence assembled:',OUT)


if __name__=='__main__':
    main()
