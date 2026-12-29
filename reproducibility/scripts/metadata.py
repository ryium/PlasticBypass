"""Synchronize local publication metadata. No network, author lookup or Git calls."""
import argparse
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]


def tex(s):
    return ''.join(('\\'+c if c in '&%#$_{}' else c) for c in s)


REQUIRED = ('author','owner','repository','title','year','version')
OPTIONAL = ('affiliation','email','orcid')


def identity_ready(cfg):
    keys = REQUIRED + tuple(k for k in OPTIONAL if k in cfg)
    return all(cfg.get(k) and str(cfg[k]).strip()
               and not str(cfg[k]).lstrip().upper().startswith(('TODO','TBD')) for k in keys)


def make():
    cfg = json.loads((ROOT/'publication.json').read_bytes())
    if not identity_ready(cfg):
        raise ValueError('Missing or unfinished publication metadata')
    for v in cfg.values():
        if isinstance(v, str) and re.search(r'[\x00-\x1f\\{}^~]', v):
            raise ValueError('Metadata must be plain, nonempty single lines')
    a, owner, title, year = [cfg[k] for k in ('author','owner','title','year')]
    org, email, orcid = (cfg.get(k,'') for k in OPTIONAL)
    url = 'https://github.com/'+owner+'/'+cfg['repository']
    paper_url = url+'/blob/main/paper/PlasticBypass.pdf'
    person = {'name':a}
    if orcid:
        if not re.fullmatch(r'\d{4}-\d{4}-\d{4}-\d{3}[\dX]',orcid):
            raise ValueError('Enter the bare ORCID or omit the field')
        person['orcid'] = 'https://orcid.org/'+orcid
    if email:
        if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',email):
            raise ValueError('Invalid contact email')
        person['email'] = email
    # An entity author accommodates mononyms and unsplit names in CFF.
    cff = {'cff-version':'1.2.0','message':'Please cite the preprint and the exact artifact version.',
           'title':title,'type':'software','authors':[person],
           'version':cfg['version'],'repository-code':url,
           'license':['Apache-2.0','CC-BY-4.0'],
           'preferred-citation':{'type':'report','title':title,'authors':[person],
                                 'year':year,'url':paper_url,'version':cfg['version']}}
    bindings = {'PaperTitle':title, 'PaperAuthor':a, 'PaperYear':str(year)}
    author_tex = ''.join('\\newcommand{\\'+key+'}{'+tex(val)+'}\n' for key,val in bindings.items())
    lines = [tex(org)] if org else []
    if email:
        lines.append(r'\texttt{'+tex(email)+'}')
    if orcid:
        lines.append('ORCID '+tex(orcid))
    extras = ''.join(r'\\{\small '+line+'}' for line in lines)
    author_tex += r'\newcommand{\PaperDetails}{'+extras+'}\n'
    bib = ('@misc{plasticbypass'+str(year)+',\n  title = {{'+title+'}},\n'
           '  author = {{'+a+'}},\n  year = {'+str(year)+'},\n'
           '  howpublished = {Research preprint},\n  note = {Artifact '+cfg['version']+'},\n'
           '  url = {'+paper_url+'}\n}')
    readme = (ROOT/'README.md').read_text(encoding='utf-8')
    new, count = re.subn(r'(?s)(?<=\x60\x60\x60bibtex\n).*?(?=\n\x60\x60\x60)', lambda m:bib, readme)
    if count != 1:
        raise ValueError('Expected one BibTeX block')
    # JSON is a subset of YAML 1.2. Use a top-level YAML mapping for CFF readers.
    cff_text = ''.join(f'{k}: {json.dumps(v,ensure_ascii=False)}\n' for k,v in cff.items())
    return {'paper/identity.tex':author_tex, 'CITATION.cff':cff_text,
            'README.md':new}


def check(write=False):
    for name,text in make().items():
        path = ROOT/name
        if write:
            path.write_text(text,encoding='utf-8',newline='\n')
        elif path.read_bytes() != text.encode('utf-8'):
            raise ValueError('Metadata out of sync: '+name)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    check(parser.parse_args().write)
