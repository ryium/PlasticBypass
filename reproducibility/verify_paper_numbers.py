"""Check every numeric token in the paper, both READMEs, results and review documents."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE/'scripts'))
from recount import json_file, recount, require
from figures import render
import metadata

NUMBER = re.compile(r'(?:(?<!-)[+\-−])?\d+(?:\.\d+)?(?:[eE][+\-]?\d+)?')
FILES = {'paper/main.tex', 'README.md', 'README.ja.md', 'docs/RESULTS.md', 'docs/RESULTS.ja.md',
         'docs/LIMITATIONS_AND_CAVEATS.md', 'docs/REVIEWER_RESPONSE_MATRIX.md'}


def number_tokens(text):
    # metadata.check covers the entire generated BibTeX block, including its year.
    stripped = re.sub(r'(?s)(?<=\x60\x60\x60bibtex\n).*?(?=\n\x60\x60\x60)', 'CITATION_BLOCK', text)
    return [m.group() for m in NUMBER.finditer(stripped)]


def value(token, results):
    if isinstance(token, str):
        return token
    key, spec = token
    node = results
    for field in key.split('.'):
        node = node[field]
    require(type(node) in (int,float), 'nonnumeric claim '+key)
    return format(node, spec)


def check_text(text, spec, results, name):
    actual = number_tokens(text)
    require(len(actual)==len(spec), f'{name} numerical token count {len(actual)} vs {len(spec)}')
    for i,(got,tok) in enumerate(zip(actual,spec),1):
        expected = value(tok,results)
        require(got==expected, f'{name} number {i}, {tok}: got {got}, expected {expected}')
    n = sum(isinstance(t,list) for t in spec)
    return {'recomputed_or_protocol':n,'fixed':len(spec)-n,'total':len(spec)}


def verify(directory):
    metadata.check()
    ledger = json_file(BASE/'numeric_map.json')
    require(set(ledger)==FILES, 'unexpected document list')
    results = recount(directory)
    docs = {p:check_text((BASE.parent/p).read_text(encoding='utf-8'), ledger[p],results,p)
            for p in sorted(ledger)}
    summary = Counter()
    for d in docs.values():
        summary.update(d)
    figure_files = render(results)
    return dict(status='PASS',documents=docs,tokens=dict(summary),figure_files=figure_files,
                matched_mask_positions=results['matched'],crossover_blocks=results['test']['blocks'],
                largest_passing_depth=results['decision']['depth'],
                conditional_floor_crossing=results['decision']['crossing'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('release',type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.release),indent=2,sort_keys=True))
