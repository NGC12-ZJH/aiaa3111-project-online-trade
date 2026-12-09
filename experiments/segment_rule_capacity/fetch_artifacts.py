"""Download and safely restore SHA-256-pinned supplementary evidence."""
import argparse,hashlib,json,shutil,urllib.request,zipfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
    return h.hexdigest()
def restore(archive,out,inventory):
    out=out.resolve()
    with zipfile.ZipFile(archive) as z:
        for entry in z.infolist():
            target=(out/entry.filename).resolve()
            if not target.is_relative_to(out) or entry.filename not in inventory:raise ValueError('Unexpected archive member')
            if target.exists() and sha(target)!=inventory[entry.filename]['sha256']:raise ValueError(f'Conflicting existing file: {target}')
        for entry in z.infolist():
            target=out/entry.filename
            if target.exists():continue
            target.parent.mkdir(parents=True,exist_ok=True)
            tmp=target.with_name(target.name+'.download')
            with z.open(entry) as src,tmp.open('wb') as dst:shutil.copyfileobj(src,dst)
            if sha(tmp)!=inventory[entry.filename]['sha256']:raise ValueError('Extracted file hash mismatch')
            tmp.replace(target)
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--cache',type=Path,required=True);p.add_argument('--only');a=p.parse_args()
    manifest=json.loads((HERE/'artifact_manifest.json').read_text());inventory=json.loads((HERE/'all_files.sha256.json').read_text())
    selected=[v for v in manifest['archives'] if a.only is None or v['name']==f'segment-{a.only}.zip']
    if not selected:raise ValueError('Unknown archive group')
    a.cache.mkdir(parents=True,exist_ok=True)
    for artifact in selected:
        path=a.cache/artifact['name']
        if not path.exists():
            tmp=path.with_suffix('.partial')
            with urllib.request.urlopen(artifact['url'],timeout=120) as src,tmp.open('wb') as dst:shutil.copyfileobj(src,dst)
            if sha(tmp)!=artifact['sha256']:raise ValueError('Download hash mismatch')
            tmp.replace(path)
        if path.stat().st_size!=artifact['bytes'] or sha(path)!=artifact['sha256']:raise ValueError('Archive hash mismatch')
        restore(path,a.out,inventory);print('Verified and restored',path.name,flush=True)
if __name__=='__main__':main()
