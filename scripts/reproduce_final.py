"""Portable entry point for the frozen 1123 experiment; never overwrite originals."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]


def command(args, cwd=ROOT):
    print('+', ' '.join(map(str, args)), flush=True)
    subprocess.run(list(map(str, args)), cwd=cwd, check=True)


def python(script, *args, cwd=ROOT):
    command([sys.executable, '-X', 'utf8', '-B', script, *args], cwd)


def stage(destination, full):
    destination = destination.resolve()
    if destination.is_relative_to(ROOT):
        raise SystemExit('Choose --work outside the source checkout to avoid recursive copies.')
    if destination.exists():
        raise SystemExit(f'Refusing to overwrite {destination}; choose a NEW --work directory.')
    # Fail before copying if the pinned data blobs are absent (e.g. ZIP/shallow download).
    spec = json.loads((ROOT / 'configs/validation.json').read_text(encoding='utf-8'))
    for ref in (spec['a_snapshot_commit'], spec['c_handoff_commit']):
        command(['git', 'cat-file', '-e', ref + '^{commit}'])
    destination.mkdir(parents=True)
    repo = destination / 'repository'
    repo.mkdir()
    tracked = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0')
    for name in filter(None, tracked):
        source = ROOT / name
        if source.is_file():
            target = repo / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
    # A small local Git object-store link supports the existing git-show data loader.
    # The source checkout is read-only; no refs or working files there are changed.
    command(['git', 'init', '--quiet', repo])
    objects = subprocess.check_output(['git', 'rev-parse', '--git-path', 'objects'], cwd=ROOT, text=True).strip()
    objects = (ROOT / objects).resolve()
    info = repo / '.git/objects/info'
    info.mkdir(exist_ok=True)
    (info / 'alternates').write_bytes((objects.as_posix() + '\n').encode('utf-8'))
    for year in ('1122', '1123'):
        shutil.copytree(ROOT / 'experiments' / year, destination / year)
    shutil.copytree(ROOT / 'experiments/1123/replay_inputs/1122', destination / '1122', dirs_exist_ok=True)
    if full:
        # Retain published results as an explicit reference; new results start empty.
        (destination / '1123/results').rename(destination / '1123/results_published')
    python(repo / 'scripts/prepare_validation_inputs.py', cwd=repo)
    return repo, destination / '1123'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('replay', 'full', 'supplements', 'discovery-review'))
    parser.add_argument('--work', type=Path, required=True, help='NEW directory; must stay available while running')
    args = parser.parse_args()
    started = time.monotonic()
    work = args.work.resolve()
    repo, project = stage(work, args.mode == 'full')
    if args.mode == 'full':
        out = project / 'results'
        for action in ('discovery', 'validation', 'freeze', 'test'):
            python(project / 'run.py', action, '--repo', repo, '--out', out)
    elif args.mode == 'replay':
        out = project / 'results_replay'
        shutil.copytree(project / 'results', out, ignore=shutil.ignore_patterns('test'))
        python(project / 'run.py', 'test', '--repo', repo, '--out', out)
    elif args.mode == 'discovery-review':
        python(project / 'review_followup/run.py', '--project', project,
               '--out', project / 'review_followup/results_replay')
    else:
        out = project / 'test_utility/results_replay'
        for action in ('freeze', 'test'):
            python(project / 'test_utility/run.py', action, '--project', project, '--out', out)
        out = project / 'review_followup/test/results_replay'
        for action in ('freeze', 'test'):
            python(project / 'review_followup/test/run.py', action, '--project', project,
                   '--snapshot-repo', repo, '--out', out)
        python(project / 'review_followup/test_distinct/run.py', '--project', project,
               '--snapshot-repo', repo, '--out', project / 'review_followup/test_distinct/results_replay')
    manifest = {'mode': args.mode, 'seconds': time.monotonic() - started,
                'python': sys.version, 'source_commit': subprocess.check_output(
                    ['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
                'work': str(work), 'status': 'completed'}
    (work / 'run_summary.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    print(f'Completed {args.mode}. Results: {work}', flush=True)


if __name__ == '__main__':
    main()
