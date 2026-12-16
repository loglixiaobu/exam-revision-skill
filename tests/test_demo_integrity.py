"""Check sample files independently of the local Git checkout's line endings."""
import hashlib
import json
from pathlib import Path
import unittest

from pypdf import PdfReader


EXAMPLES = Path(__file__).resolve().parents[1] / 'examples'


def verify_demo_inputs(folder):
    manifest = EXAMPLES / 'demo-output' / '_sources' / 'manifest.json'
    files = json.loads(manifest.read_text(encoding='utf-8'))['files']
    for item in files:
        path = folder / item['file']
        if hashlib.sha256(path.read_bytes()).hexdigest() != item['sha256']:
            raise ValueError(f'Demo bytes changed: {path.name}. Check Git line endings.')
        if path.suffix.lower() == '.pdf':
            with path.open('rb') as stream:
                pdf = PdfReader(stream, strict=True)
                if len(pdf.pages) != len(item['units']) or not all(
                        page.extract_text().strip() for page in pdf.pages):
                    raise ValueError(f'Incomplete demo PDF: {path.name}')


class DemoIntegrityTests(unittest.TestCase):
    def test_original_inputs_match_the_example_and_have_readable_pages(self):
        verify_demo_inputs(EXAMPLES / 'demo-inputs')
