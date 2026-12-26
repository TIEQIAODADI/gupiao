"""2026-12-26 · UI v0.10 for v0.9 snapshots. Sources are the original v0.8/v0.9 CSVs."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HISTORY = ROOT.parent / '2026-12-25-v0.8' / 'summary.csv'
GAPS = ROOT.parent / '2026-12-25-v0.9' / 'gap.csv'


def rows(path, digest):
    if hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest() != digest:
        raise ValueError(f'Review source changed: {path.name}')
    with path.open(encoding='utf-8', newline='') as stream:
        return list(csv.DictReader(stream))


def render(offline=False):
    stats = rows(HISTORY, 'c488a7e8ed8b693299ea537eea921610cf0e1bab4ed796afe1a53d54edb2f2d0')
    gaps = rows(GAPS, '2ff4af42073027f54ea06167e418a6c5148e037fcc09774243450c951efc811c')
    config = json.dumps(dict(offline=offline, stats=stats, gaps=gaps)).replace('<', r'\u003c')
    template = (ROOT / 'index.html').read_text(encoding='utf-8')
    for token, value in [('/*STYLE*/', (ROOT / 'desk.css').read_text(encoding='utf-8')),
                         ('/*DATA*/', config),
                         ('/*SCRIPT*/', (ROOT / 'desk.js').read_text(encoding='utf-8'))]:
        if template.count(token) != 1 or '</script' in value.lower():
            raise ValueError(token)
        template = template.replace(token, value)
    return template


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path, help='New HTML file in a staging folder')
    parser.add_argument('--offline', action='store_true', help='Start in strategy review, without network calls')
    args = parser.parse_args()
    page = render(args.offline)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf-8') as out:
        out.write(page)
