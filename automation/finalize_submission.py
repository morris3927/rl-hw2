"""Hash, audit, and ZIP only the deliverable payload; exclude workspace secrets/build junk."""
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'submission'
NAME='HW2_M144020057_楊翊愷'
ARCHIVE=ROOT/(NAME+'.zip')
EXCLUDED={'report.pdf','report.log','AUDIT.json','MANIFEST.sha256'}


def files():
    return sorted(p for p in SOURCE.rglob('*') if p.is_file()
                  and not any(s.startswith('.') or s=='__pycache__' for s in p.relative_to(SOURCE).parts)
                  and p.suffix not in ['.pyc','.pyo','.aux','.out','.synctex']
                  and not (p.parent==SOURCE and p.name in EXCLUDED))


def main():
    payload=files()
    secrets=[]
    environment=ROOT.parent/'.env'
    if environment.exists():
        for line in environment.read_text().splitlines():
            key,separator,value=line.strip().partition('=')
            if separator and not key.startswith('#'):
                parsed=shlex.split(value,comments=True)
                if parsed and len(parsed[0])>=5:
                    secrets.append(parsed[0].encode())
    for path in payload:
        blob=path.read_bytes()
        assert not any(value in blob for value in secrets),f'Credential material found in {path.relative_to(SOURCE)}'
    manifest=''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p.relative_to(SOURCE))+'\n'
                     for p in payload)
    (SOURCE/'MANIFEST.sha256').write_text(manifest)
    process=subprocess.run([sys.executable,str(SOURCE/'tools/audit_submission.py')],
                           capture_output=True,text=True)
    if process.returncode:
        raise RuntimeError(process.stdout+process.stderr)
    audit=json.loads(process.stdout)
    (SOURCE/'AUDIT.json').write_text(json.dumps(audit,indent=2)+'\n')
    temporary=ARCHIVE.with_suffix('.zip.partial')
    members=payload+[SOURCE/'MANIFEST.sha256',SOURCE/'AUDIT.json']
    with zipfile.ZipFile(temporary,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for path in members:
            archive.write(path,str(Path(NAME)/path.relative_to(SOURCE)))
    with zipfile.ZipFile(temporary) as archive:
        assert archive.testzip() is None
        assert all(name.startswith(NAME+'/') and '..' not in Path(name).parts for name in archive.namelist())
    temporary.replace(ARCHIVE)
    digest=hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()
    (ARCHIVE.with_suffix('.zip.sha256')).write_text(digest+'  '+ARCHIVE.name+'\n')
    print(json.dumps(dict(archive=str(ARCHIVE),bytes=ARCHIVE.stat().st_size,files=len(members),
                          sha256=digest,audit=audit),indent=2))


if __name__=='__main__':
    main()
