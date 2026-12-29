"""Unit tests use deterministic fixtures, not benchmark answers or local data."""
import json
import math
import zlib
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from verify_paper_numbers import check_text
from recount import paired, holm, mcnemar, masks, geometry, timing_window, check_rows, read_packages
from audit_public import safe_name, scan, validate_source, links
from metadata import check, identity_ready, make
from audit_public import check_phases, scan_pdf
from figures import Page, mechanism


class Statistics(unittest.TestCase):
    def test_signflip_minimum_and_identical_interval(self):
        r = paired([math.log(1.25)]*6)
        self.assertEqual(r['p'],1/64)
        for k in ('change','low','high'):
            self.assertAlmostEqual(r[k],25)

    def test_ties_honored(self):
        self.assertEqual(paired([0]*6)['p'],1)
        self.assertEqual(paired([1]*5+[0])['p'],2/64)

    def test_lower_is_better(self):
        self.assertEqual(paired([-0.05]*6,False)['p'],1/64)
        self.assertEqual(paired([-0.05]*6,True)['p'],1)

    def test_no_token_pseudoreplication(self):
        with self.assertRaises(ValueError):
            paired([1]*576)

    def test_holm_family(self):
        tests=holm({k:{'p':1/64} for k in 'ASL'})
        self.assertTrue(all(r['adj']==3/64 for r in tests.values()))
        mixed=holm({k:{'p':p} for k,p in zip('abc',[.03,.04,.99])})
        self.assertEqual([t['adj'] for t in mixed.values()],[.09,.09,.99])

    def test_paired_binary(self):
        x=[dict(id=i,passed=True) for i in range(4)]
        y=[dict(id=i,passed=False) for i in range(4)]
        self.assertEqual(mcnemar(x,y)['p'],.125)
        self.assertEqual(mcnemar(x,x)['p'],1)
        with self.assertRaises(ValueError):
            mcnemar(x,y[::-1])


class Rows(unittest.TestCase):
    def test_boundary_inside_question(self):
        rows=[{'offset':98,'times':[10,30,80],'steps':3},
              {'offset':101,'times':[50],'steps':1}]
        self.assertAlmostEqual(timing_window(rows,100,102),2e7)
        self.assertAlmostEqual(timing_window(rows,0,100),2e9/30)

    def test_free_mask_early_and_late(self):
        d=[dict(id='q',mask='1100',steps=2)]
        for bits in ('11','1100','110000'):
            f=[dict(id='q',mask=bits,steps=len(bits)//2)]
            self.assertEqual(masks(d,f,2),min(len(bits),4))
        with self.assertRaises(ValueError):
            masks(d,[dict(id='q',mask='110001',steps=3)],2)

    def test_unequal_records(self):
        sizes={46:128,47:256}
        r=dict(steps=1,mask='01',hits=1,reservation=2*336*4*(4096+336),
               pinned=11722756096,disk_B=1024,requested=1024)
        check_rows([r],2,sizes)
        with self.assertRaises(ValueError):
            check_rows([dict(r,mask='10')],2,sizes)
        with self.assertRaises(ValueError):
            check_rows([dict(r,disk_B=1023)],2,sizes)

    def test_pooled_drift_and_empty_hits(self):
        r=dict(kl=[0,.2],match=[1,0],hits=[],mask='0'*32,drift=[[0.]*94])
        q=geometry([r],32)
        self.assertIsNone(q['tail'])
        self.assertIsNone(q['E'])
        self.assertEqual(q['top'],50)
        self.assertEqual(q['kl'],.1)
        rows=[]
        for a,b in [(.25,.5),(.75,.25)]:
            curve=[0.]*94
            curve[62]=a
            curve[93]=b
            rows.append(dict(r,drift=[curve]))
        self.assertEqual(geometry(rows,32)['tail'],.75)

    def test_hit_index(self):
        r=dict(kl=[0,0],match=[1,1],hits=[[0,32,1,1,0,0,1,0,1]],
               mask='1'+'0'*31,drift=[[0.]*94])
        with self.assertRaises(ValueError):
            geometry([r],32)


class Publication(unittest.TestCase):
    def test_changed_claim_or_sign_fails(self):
        spec=['1',['k','+.2f']]
        check_text('D1 +4.05%',spec,{'k':4.051},'fixture')
        for text in ['D1 -4.05%','D1 +4.06%','D1','D1 +4.05% 5']:
            with self.assertRaises(ValueError):
                check_text(text,spec,{'k':4.051},'fixture')

    def test_relative_member_names(self):
        self.assertTrue(safe_name('data/one.json'))
        for path in ('../hidden','data/../two','/abs','a\\b','a//b'):
            self.assertFalse(safe_name(path))

    def test_reject_profile_and_output(self):
        for value in ('X'+':'+'/private', 'Y'+':'+chr(92)+'private',
                      'chat'+'-scratch', 'file'+':'+'//tmp',
                      '{"'+'solution'+'":"omitted"}'):
            with self.assertRaises(ValueError):
                scan('fixture.json',value)

    def test_reader_order(self):
        paper = (HERE.parent/'paper/main.tex').read_text(encoding='utf-8')
        for a,b in [('Phase 3','Phase 4'), ('figures/decay.pdf','figures/depth.pdf'),
                    ('figures/mechanism.pdf','figures/controls.pdf')]:
            with self.assertRaises(ValueError):
                check_phases(paper.replace(a,b))

    def test_markdown_links_and_section_ids(self):
        root = HERE.parent
        for folder in (root, root/'docs', HERE):
            for doc in folder.glob('*.md'):
                links(doc, doc.read_text(encoding='utf-8'))

    def test_catch_case_and_fragment_errors(self):
        path = HERE.parent/'README.ja.md'
        for bad in ('docs/results.ja.md', 'docs/RESULTS.ja.md#missing', '#absent', '../outside'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                links(path, '[read]('+bad+')')

    def test_validate_asset_names_before_opening_archives(self):
        from unittest.mock import patch
        for name in ('../pb-context-v1.zip', 'pb-controls-v1.zip'):
            names = ['pb-controls-v1.zip', 'pb-scaling-v1.zip', 'pb-unseen-v1.zip', name]
            listing = '\n'.join('0'*64 + '  ' + item for item in names)
            with patch.object(Path, 'read_text', return_value=listing), self.subTest(name=name):
                with self.assertRaisesRegex(ValueError, 'unexpected release filename'):
                    read_packages(HERE)

    def test_missing_archive_setup_hint(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, 'ARTIFACT_APPENDIX'):
                read_packages(Path(folder))

    def test_publication_outputs(self):
        self.assertEqual(set(make()),{'paper/identity.tex','CITATION.cff','README.md'})

    def test_author_without_contact_fields(self):
        cfg = {'author':'Author', 'owner':'owner', 'repository':'repo', 'year':2026,
               'version':'1.0', 'title':'A study'}
        self.assertTrue(identity_ready(cfg))
        for value in [None, '', ' ', ' TBD', 'ToDo (sample)']:
            self.assertFalse(identity_ready(dict(cfg,author=value)))

    def test_preprint_and_citations(self):
        root = HERE.parent
        cfg = json.loads((root/'publication.json').read_bytes())
        rel = 'paper/PlasticBypass.pdf'
        scan_pdf(rel,(root/rel).read_bytes())
        for name in ['README.md','README.ja.md']:
            self.assertIn(']('+rel+')',(root/name).read_text(encoding='utf-8'))
        files = make()
        url = 'https://github.com/{owner}/{repository}/blob/main/'.format(**cfg)+rel
        self.assertIn(url,files['CITATION.cff'])
        self.assertIn(url,files['README.md'])
        self.assertIn('author = {{'+cfg['author']+'}}',files['README.md'])
        for value in files.values():
            self.assertNotIn('TODO',value)

    def test_pdf_checks_inflate_streams(self):
        def fixture(content):
            body = zlib.compress(content)
            return (b'%PDF-1.7\n1 0 obj\n<< /Filter /FlateDecode /Length '
                    + str(len(body)).encode()+b' >>\nstream\n'+body+b'\nendstream\nendobj\n%%EOF')
        scan_pdf('fixture.pdf',fixture(b'(Normal text)'))
        for data in [b'/OpenAction', b'/JavaScript', b'(Z'+b':'+b'/private)',b'/Launch']:
            with self.assertRaises(ValueError):
                scan_pdf('fixture.pdf',fixture(data))

    def test_figure_labels(self):
        p = Page(100,'Title','Description')
        p.label(12,40,'Left')
        p.label(695,40,'Right',anchor='end')
        with self.assertRaises(ValueError):
            p.label(16,42,'Collision')
        with self.assertRaises(ValueError):
            p.label(690,70,'Too wide')

    def test_diagram_reads_threshold_from_protocol(self):
        for tau in [0.70,0.83]:
            files = mechanism({'system':{'tau':tau}}).files()
            for ext in ['svg','pdf']:
                payload = files[ext]
                self.assertGreaterEqual(payload.count(f'{tau:.2f}'.encode()), 2)
                self.assertIn(b'No SSD reads',payload)
                self.assertIn(b'D1 decay on P only',payload)
                self.assertIn(b'RLS update of W and P',payload)

    def test_source(self):
        self.assertEqual(validate_source()['figures'],6)
        check()


if __name__ == '__main__':
    unittest.main()
