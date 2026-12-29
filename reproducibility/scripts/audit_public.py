"""Local, offline release-candidate checks. Never creates a remote or uploads data."""
import argparse
from collections import Counter
import json
import os
import posixpath
from urllib.parse import unquote
from pathlib import Path, PurePosixPath
import re
import sys
import zlib
from xml.etree import ElementTree
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import metadata
from figures import FIGURES, PHASE_FIGURES
from recount import BASE, protocols, read_packages, require

ROOT = BASE.parent
REJECT = {
    'drive path': r'(?i)(?<![a-z])(?:[a-z]:[\\/]|file:[/]{2})',
    'profile path': r'(?i)(?:[\\/](?:users|home|appdata|profiles)[\\/]|chat[-_]scratch|[\\/]local[\\/]temp[\\/])',
    'network share': r'(?m)(?:^|\s)\\{2,}[\w.-]+\\',
    'private key': r'-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----',
    'credential': r'\b(?:gh[pousr]_[a-zA-Z0-9]{32,}|github_pat_[a-zA-Z0-9_]{30,}|hf_[a-zA-Z0-9]{29,}|sk-[\w-]{32,}|AKIA[A-Z0-9]{16})\b',
    'credential URL': r'https?://[^\s/]+:[^\s/]+@',
    'network target': r'(?i)https?://(?:localhost|127\.|10\.|192\.168\.|172\.(?:1[6-9]|2\d|3[01])\.)',
}
PATTERNS = {k:re.compile(v) for k,v in REJECT.items()}
DENY = {'.zip','.tar','.gz','.whl','.gguf','.safetensors','.parquet','.ckpt','.pt',
        '.pth','.bin','.npy','.npz','.so','.dll','.exe','.pkl','.pickle','.env','.key','.pem'}
FIELDS = {'prompt','generated','solution','text','answer','gold','input_ids','token_ids',
          'password','access_token','api_key','email_address','hostname','username','user_path'}


def scan(name, text):
    for k,pattern in PATTERNS.items():
        require(not pattern.search(text), f'{name}: {k}')
    user = Path.home().name
    if len(user) >= 5 and user.lower() not in ('runner','public','admin','users','default','guest'):
        require(not re.search(r'(?i)(?<!\w)'+re.escape(user)+r'(?!\w)',text), f'{name}: account')
    if name.endswith(('.json','.jsonl')):
        key_match = re.compile(r'"('+'|'.join(sorted(FIELDS))+r')"\s*:', re.I)
        require(not key_match.search(text), f'{name}: excluded JSON field')


def scan_pdf(name, data):
    """Inspect the direct-length streams produced by our figure writer and pdfTeX."""
    require(data.startswith(b'%PDF-') and data.rstrip().endswith(b'%%EOF'), name)
    objects = re.compile(rb'(?m)^\d+ 0 obj\n<<((?:(?!^endobj\n)[\s\S])*?)>>\nstream\n')
    pieces = []
    offset = 0
    for obj in objects.finditer(data):
        require(obj.start() >= offset and b'\nstream\n' not in data[offset:obj.start()], name)
        pieces.append(data[offset:obj.end()])
        header = obj[1]
        length = re.search(rb'/Length\s+(\d+)\b', header)
        require(length is not None, 'missing stream size in '+name)
        offset = obj.end()+int(length[1])
        require(data.startswith((b'\nendstream', b'endstream'), offset), 'stream boundary in '+name)
        body = data[obj.end():offset]
        if b'/Filter' in header:
            require(re.search(rb'/Filter\s*/FlateDecode\b',header), 'unexpected encoding in '+name)
            body = zlib.decompress(body)
        # Type 1 font programs have a plaintext header and an encrypted eexec segment.
        # Arbitrary cipher bytes can look like drive letters. Keep all readable sections.
        if body.startswith(b'%!PS-AdobeFont-1.0:') and b'/Length2' in header:
            clear, encrypted = (int(re.search(rb'/Length'+n+rb'\s+(\d+)',header)[1])
                                for n in (b'1',b'2'))
            require(body[:clear].rstrip().endswith(b'currentfile eexec')
                    and clear+encrypted<=len(body), 'font boundary in '+name)
            body = body[:clear]+body[clear+encrypted:]
        pieces.append(body)
    require(b'\nstream\n' not in data[offset:], 'unparsed PDF stream in '+name)
    pieces.append(data[offset:])
    decoded = b'\n'.join(pieces).replace(b'\x00',b'')
    for content in (data, decoded):
        require(not re.search(rb'/(?:JavaScript|Launch|EmbeddedFile|OpenAction)\b',content),name)
    scan(name,decoded.decode('latin-1'))


def safe_name(path):
    bits = PurePosixPath(path)
    return (not bits.is_absolute() and bits.as_posix()==path and '..' not in bits.parts
            and ':' not in path and '\\' not in path and '\x00' not in path)


def check_phases(text):
    """Pair the five reader-facing phases with their own figures, in order."""
    sections = re.split(r'\\subsection\*\{Phase (\d+)\\quad ', text)
    ids = [str(i+1) for i in range(len(PHASE_FIGURES))]
    require(sections[1::2] == ids, 'paper phase sequence')
    intro = re.findall(r'\\includegraphics\[[^]]+\]\{([^}]+)\}', sections[0])
    require(intro == ['figures/mechanism.pdf'], 'expected mechanism before the results')
    for (name,_),section in zip(PHASE_FIGURES,sections[2::2]):
        figs = re.findall(r'\\includegraphics\[[^]]+\]\{([^}]+)\}', section)
        require(figs == ['figures/'+name+'.pdf'], 'wrong phase figure: '+name)
    for suffix in ('.md','.ja.md'):
        name = 'README'+suffix
        summary = (ROOT/name).read_text(encoding='utf-8')
        overview = re.findall(r'!\[[^]]*\]\(([^)]+)\)',summary)
        require(overview == ['paper/figures/mechanism.svg'], 'missing overview in '+name)
        guide = 'docs/RESULTS'+suffix
        require(']('+guide+')' in summary, 'missing results link in '+name)
        doc = (ROOT/guide).read_text(encoding='utf-8')
        parts = re.split(r'^## Phase (\d+) ',doc,flags=re.M)
        require(parts[1::2] == ids, 'phase sequence in '+guide)
        for (stem,_),section in zip(PHASE_FIGURES,parts[2::2]):
            images = re.findall(r'!\[[^]]*\]\(([^)]+)\)',section)
            require(images == ['../paper/figures/'+stem+'.svg'], 'wrong phase figure in '+guide)
    appendix = (BASE/'ARTIFACT_APPENDIX.md').read_text(encoding='utf-8')
    require(re.findall(r'^\| Phase (\d+) \|',appendix,re.M) == ids, 'artifact phase index')
    makefile = (ROOT/'paper/Makefile').read_text(encoding='utf-8')
    paths = ['figures/'+name+'.pdf' for name,_ in FIGURES]
    require(re.findall(r'figures/[a-z]+\.pdf',makefile) == paths, 'figure build dependencies')


def validate_source():
    text = (ROOT/'paper/main.tex').read_text(encoding='utf-8')
    bib = (ROOT/'paper/references.bib').read_text(encoding='utf-8')
    cites = {key for group in re.findall(r'\\cite\{([^}]+)\}',text) for key in group.split(',')}
    ids = re.findall(r'@\w+\{([^,]+),',bib)
    require(len(ids)==len(set(ids)) and set(ids)==cites,'bibliography coverage')
    labels = re.findall(r'\\label\{([^}]+)\}',text)
    require(len(labels)==len(set(labels)) and set(re.findall(r'\\ref\{([^}]+)\}',text)) <= set(labels),
            'unresolved internal references')
    stack = []
    for command,section in re.findall(r'\\(begin|end)\{([^}]+)\}',text):
        if command=='begin':
            stack.append(section)
        else:
            require(stack and stack.pop()==section,'TeX environment mismatch')
    require(not stack, 'incomplete TeX environment')
    for item in [text,bib,(ROOT/'paper/identity.tex').read_text(encoding='utf-8')]:
        level=0
        for slashes, token in re.findall(r'(\\*)([{}])',item):
            if len(slashes)%2:
                continue
            level += 1 if token=='{' else -1
            require(level>=0, 'unexpected closing brace')
        require(level==0, 'unclosed brace')
        require(not re.search(r'\\(?:write18|openout|openin|immediate|catcode)\b',item),'unsafe TeX')
    for table in re.findall(r'\\begin\{tabular\}\{([rlc]+)\}(.*?)\\end\{tabular\}',text,re.S):
        for row in re.split(r'\\\\',table[1])[:-1]:
            require(row.count('&')==len(table[0])-1,'table column count')
    figs = re.findall(r'\\includegraphics\[[^]]+\]\{([^}]+)\}',text)
    check_phases(text)
    require(len(figs)==len(FIGURES) and all((ROOT/'paper'/f).is_file() for f in figs),'missing figure')
    return {'references':len(cites),'figures':len(figs)}


def heading_ids(text):
    """Heading slugs for the plain ATX headings in these guides, including Japanese."""
    ids = set()
    for title in re.findall(r'^#{1,6}[ \t]+(.+)$', text, re.M):
        stem = re.sub(r'[^\w -]', '', title.strip().lower()).replace(' ', '-')
        slug = stem
        counter = 0
        while slug in ids:
            counter += 1
            slug = f'{stem}-{counter}'
        ids.add(slug)
    return ids


def links(path, text):
    root_dir = path.parent.relative_to(ROOT).as_posix()
    for value in re.findall(r'\]\(([^)]+)\)', text):
        if value.startswith(('https://', 'http://')):
            continue
        file, _, fragment = value.partition('#')
        relative = posixpath.normpath(posixpath.join(root_dir, unquote(file) or path.name))
        issue = f'broken relative link in {path.name}: {value}'
        require(safe_name(relative), issue)
        target = ROOT
        for part in PurePosixPath(relative).parts:
            # A link that resolves only on case-insensitive filesystems breaks on GitHub.
            require(target.is_dir() and part in {p.name for p in target.iterdir()}, issue)
            target = target / part
            require(not target.is_symlink() and target.resolve().is_relative_to(ROOT), issue)
        if fragment and target.suffix == '.md':
            headings = heading_ids(target.read_text(encoding='utf-8'))
            require(unquote(fragment) in headings, issue)


def tree_files():
    for root,dirs,files in os.walk(ROOT):
        dirs[:]=[d for d in dirs if d not in {'.git','__pycache__'}]
        for d in dirs:
            path = Path(root)/d
            require(not path.is_symlink() and path.resolve().is_relative_to(ROOT),'external directory')
        for name in files:
            p=Path(root)/name
            if p.parent==ROOT/'paper' and p.suffix in {'.log','.aux','.bbl','.blg','.out','.toc'}:
                continue
            require(not p.is_symlink() and p.resolve().is_relative_to(ROOT),'external file')
            yield p


def inspect(release, require_identity=False):
    metadata.check()
    cfg=json.loads((ROOT/'publication.json').read_bytes())
    if require_identity:
        require(metadata.identity_ready(cfg), 'author review pending')
        require((ROOT/'paper/PlasticBypass.pdf').is_file(), 'preprint PDF missing')
    protocols()
    read_packages(release)
    checks=Counter()
    for p in tree_files():
        tag=p.relative_to(ROOT).as_posix()
        require(safe_name(tag) and p.suffix.lower() not in DENY, 'unexpected file: '+tag)
        require(p.stat().st_size < 10_000_000,'repository file size: '+tag)
        scan('name',tag)
        checks['files']+=1
        if p.suffix=='.pdf':
            data=p.read_bytes()
            scan_pdf(tag, data)
            if p.parent.name=='figures':
                require(b'/Filter' not in data and b'/Image' not in data,tag)
                require(data[int(data.split(b'startxref\n')[-1].splitlines()[0]):].startswith(b'xref'),tag)
                checks['vector_pdfs']+=1
            continue
        text=p.read_text(encoding='utf-8')
        scan(tag,text)
        if p.suffix=='.json':
            json.loads(text)
        if p.suffix=='.md':
            links(p,text)
        if p.suffix=='.py':
            compile(text,tag,'exec')
        if p.suffix=='.svg':
            doc=ElementTree.fromstring(text)
            require(all(node.tag.split('}')[-1] in {'svg','path','rect','text','title','desc'}
                        for node in doc.iter()), 'unexpected SVG element')
            checks['svg']+=1
    for line in (BASE/'RELEASE_SHA256SUMS.txt').read_text('ascii').splitlines():
        _,name=line.split()
        with ZipFile(release/name) as z:
            require(not z.comment, 'archive comment')
            for entry in z.infolist():
                n=entry.filename
                require(safe_name(n) and n.endswith(('.json','.jsonl')) and not entry.comment
                        and not entry.extra and not entry.is_dir(), 'archive contents: '+n)
                scan('archive path',n)
                scan(n,z.read(n).decode('utf-8'))
                checks['members']+=1
            checks['archives']+=1
    require(checks['vector_pdfs']==checks['svg']==len(FIGURES),'figure pair count')
    require(checks['archives']==4,'archive count')
    return dict(status='PASS', **checks, **validate_source(),
                identity='configured' if metadata.identity_ready(cfg) else 'pending',
                manuscript_pdf=(ROOT/'paper/PlasticBypass.pdf').is_file())


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('release',type=Path)
    parser.add_argument('--require-identity',action='store_true')
    args=parser.parse_args()
    print(json.dumps(inspect(args.release,args.require_identity),indent=2))
