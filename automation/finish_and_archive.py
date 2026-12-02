"""Wait for one fixed campaign, generate analysis and archive all recoverable data."""
import argparse
import json
from pathlib import Path
import subprocess
import time
import traceback


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',type=Path,required=True)
    args = parser.parse_args()
    status = args.run/'status.json'
    root = args.run.parents[1]
    last_analysis = 0
    while True:
        data = json.loads(status.read_text())
        terminal = data['stage'] in ['completed_experiments','failed','stopped']
        if terminal or time.time()-last_analysis > 900:
            result = subprocess.run(['bash',str(root/'tools/run_python.sh'),
                                     str(root/'tools/postprocess.py'),'--run',str(args.run)],
                                    capture_output=True,text=True)
            (args.run/'postprocess.log').write_text(result.stdout+result.stderr)
            last_analysis = time.time()
        if terminal:
            archive = root/'archives'/(args.run.name+'.tar.gz')
            archive.parent.mkdir(exist_ok=True)
            temporary = archive.with_suffix('.tar.gz.partial')
            subprocess.run(['tar','-czf',str(temporary),'--exclude=__pycache__',
                            '-C',str(args.run.parent),args.run.name],check=True)
            temporary.replace(archive)
            (args.run/'archive.json').write_text(json.dumps(
                {'archive':str(archive),'bytes':archive.stat().st_size,
                 'campaign_stage':data['stage']},indent=2)+'\n')
            print(str(archive),flush=True)
            return
        time.sleep(60)


if __name__ == '__main__':
    main()
