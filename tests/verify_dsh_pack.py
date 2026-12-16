"""Check the release archive and run the packaged workflow outside the checkout."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

from test_demo_integrity import verify_demo_inputs

ROOT = Path(__file__).resolve().parents[1]


def matches_checkout(relative, data, checkout):
    if data == checkout:
        return True
    # Git may expand LF to CRLF when switching branches on Windows. Permit
    # only that difference in known text files, never in documents or images.
    if relative != 'LICENSE' and Path(relative).suffix not in {
            '.js', '.json', '.md', '.py', '.txt', '.yaml', '.yml'}:
        return False
    return data.replace(b'\r\n', b'\n') == checkout.replace(b'\r\n', b'\n')


def inspect_archive(archive, target):
    package = json.loads((ROOT / 'package.json').read_text(encoding='utf-8'))
    expected = {'package.json', 'README.md', 'LICENSE', *package['files']}
    with tarfile.open(archive, 'r:gz') as bundle:
        for member in bundle:
            relative = member.name.removeprefix('package/')
            if not member.isfile() or relative not in expected or member.name != 'package/' + relative:
                raise ValueError(f'Unexpected item {member.name}')
            expected.remove(relative)
            data = bundle.extractfile(member).read()
            if not matches_checkout(relative, data, (ROOT / relative).read_bytes()):
                raise ValueError(f'Archive differs from release source: {relative}')
            file = target / relative
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(data)
    if expected:
        raise ValueError(f'Missing files: {sorted(expected)}')


def exercise(package, work):
    env = dict(os.environ, EXAM_TEST_PACKAGE=str(package))
    subprocess.run(['node', '--test', str(ROOT / 'tests/dsh.test.mjs')], env=env,
                   cwd=work, check=True, timeout=30)

    def run(script, *args, expected=0, directory='scripts'):
        process = subprocess.run([sys.executable, '-B', '-X', 'utf8',
                                  str(package / directory / script), *map(str, args)],
                                 cwd=work, capture_output=True, encoding='utf-8', timeout=30)
        if process.returncode != expected:
            raise RuntimeError(process.stdout + process.stderr)
        return process.stdout

    demo = package / 'examples/demo-inputs'
    verify_demo_inputs(demo)
    output = work / '复习包-示例'
    run('install.py', '--check-deps')
    run('session.py', 'init', demo, '--out', output, '--mode', 'concise', '--papers', '1')
    sources = output / '_sources'
    run('extract_sources.py', demo, '--out', sources)
    manifest = json.loads((sources / 'manifest.json').read_text(encoding='utf-8'))
    assert [f['file'] for f in manifest['files']] == ['01-search.pdf', '02-boundaries.docx']
    assert [len(f['units']) for f in manifest['files']] == [2, 6]
    for entry in manifest['files']:
        assert entry['sha256'] == hashlib.sha256((demo / entry['file']).read_bytes()).hexdigest()
    text = (sources / 'sources.md').read_text(encoding='utf-8')
    assert '[S001:p0002]' in text and '[S002:b0006]' in text
    run('session.py', 'record', output, '--phase', 'extract', '--key', 'demo',
        '--file', '_sources/manifest.json', '--file', '_sources/sources.md', '--complete-phase')
    status = json.loads(run('session.py', 'status', output))
    assert status['next_phase'] == 'inventory' and status['ok']
    assert status['settings']['mode'] == 'concise' and status['settings']['papers'] == 1
    # Verify that a local edit is reported on resume and is left intact.
    (sources / 'sources.md').write_text('my notes', encoding='utf-8')
    changed = json.loads(run('session.py', 'status', output, expected=2))
    assert changed['output_changes'] and not changed['ok']
    assert (sources / 'sources.md').read_text(encoding='utf-8') == 'my notes'
    run('check_pack.py', ROOT / 'examples/demo-output', '--mode', 'both', '--papers', '3')

    # The user chose two files, not their shared ancestor or its other files.
    first = work / '选课 A' / '课件.docx'
    second = work / '选课 B' / '课件.docx'
    for path in (first, second):
        path.parent.mkdir()
        path.write_bytes((demo / '02-boundaries.docx').read_bytes())
    (first.parent / 'unselected.pdf').write_bytes(b'unselected')
    args = ['--out', '复习资料-选中', '--', first, second]
    selection = json.loads(run('collect.py', *args, directory='dsh'))
    folder = Path(selection['input'])
    assert folder == work / '复习资料-选中'
    assert sorted(p.name for p in folder.iterdir()) == ['0001-课件.docx', '0002-课件.docx']
    first.write_bytes(b'edited after collection')
    run('collect.py', *args, directory='dsh', expected=1)
    assert (folder / '0001-课件.docx').read_bytes() == (demo / '02-boundaries.docx').read_bytes()
    run('collect.py', '--out', '../outside', '--', second, directory='dsh', expected=1)
    run('collect.py', '--out', 'invalid', '--', second, first.parent, directory='dsh', expected=1)
    assert not (work / 'invalid').exists()
    extracted = json.loads(run('extract_sources.py', folder, '--out', work / 'selected-sources'))
    assert extracted['files'] == extracted['extracted'] == 2
    print('PASS: PDF/DOCX extraction, sources, resume, edits, demo checks and attachment selection')


if __name__ == '__main__':
    with TemporaryDirectory(prefix='exam-dsh-') as temp:
        cwd = Path(temp).resolve()
        module = cwd / 'plugin 期末复习'
        inspect_archive(Path(sys.argv[1]), module)
        exercise(module, cwd)
