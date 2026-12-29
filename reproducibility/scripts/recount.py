"""Offline, independent reduction of the four public observation archives.

Python 3.10+ standard library. No extraction, pickle, generated code or model access.
All percentage fields below are in points of a 0..100 scale. Deltas are signed.
"""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from math import comb, expm1, fsum, log, sqrt
from pathlib import Path
from statistics import stdev
from zipfile import ZipFile

BASE = Path(__file__).resolve().parents[1]
PRO = BASE / 'protocols'
T95 = 2.570581835636305  # two-sided 95%, five degrees of freedom


def require(ok, context):
    if not ok:
        raise ValueError(context)


def digest(b):
    return sha256(b).hexdigest()


def json_file(path):
    return json.loads(path.read_bytes())


def read_packages(directory):
    hashes = (BASE / 'RELEASE_SHA256SUMS.txt').read_text('ascii').splitlines()
    require(len(hashes) == 4, 'expected four release checksums')
    files = {}
    for line in hashes:
        signature, file = line.split()
        require(file in {'pb-controls-v1.zip', 'pb-unseen-v1.zip', 'pb-scaling-v1.zip',
                         'pb-context-v1.zip'} and file not in files, 'unexpected release filename')
        files[file] = signature
    missing = [name for name in files if not (directory / name).is_file()]
    require(not missing, 'Missing separate evidence archives: ' + ', '.join(missing)
            + '. See reproducibility/ARTIFACT_APPENDIX.md for setup and archive-free tests.')
    packages = {}
    for file, signature in files.items():
        path = directory / file
        require(digest(path.read_bytes()) == signature, 'release SHA-256 mismatch: ' + file)
        with ZipFile(path) as z:
            m = json.loads(z.read('manifest.json'))
            require(m['schema'] == 1 and file == 'pb-' + m['package'] + '-v1.zip', file)
            require(sorted(z.namelist()) == sorted(['manifest.json', *m['members']]), file)
            records = {}
            for name, checksum in m['members'].items():
                data = z.read(name)
                require(digest(data) == checksum, name)
                records[name.split('.')[0]] = ([json.loads(x) for x in data.splitlines()]
                    if name.endswith('.jsonl') else json.loads(data))
            packages[m['package']] = records
    return packages


def protocols():
    cfg = {}
    index = json_file(PRO / 'index.json')
    for name, hashes in index.items():
        file = PRO / name
        require(digest(file.read_bytes()) == hashes['distribution_sha256'], name)
        cfg[file.stem.replace('protocol_', '')] = json_file(file)
    originals = [index[k]['source_sha256'] for k in
                 ('protocol_11.json', 'protocol_11_p2_amendment.json')]
    require(cfg['11_p2_amendment']['parent'] == originals[0], 'P2 parent')
    require(cfg['11_p3_amendment']['parents'] == originals, 'P3 parents')
    return cfg


def avg(xs):
    values = list(xs)
    return fsum(values) / len(values) if values else None


def percent(a, b):
    return 100 * (a / b - 1)


def paired(delta, higher=True):
    """Fixed orientation treatment / control. Test for improvement."""
    require(len(delta) == 6, 'six blocks required')
    center = avg(delta)
    margin = T95 * stdev(delta) / sqrt(len(delta))
    oriented = [d if higher else -d for d in delta]
    count = sum(fsum(x for x, flip in zip(oriented, flags) if flip) <= 0
                for flags in product((0, 1), repeat=len(delta)))
    return dict(change=100 * expm1(center), low=100 * expm1(center - margin),
                high=100 * expm1(center + margin), p=count / 2**len(delta), log=delta)


def holm(tests):
    last = 0
    for rank, row in enumerate(sorted(tests.values(), key=lambda r: r['p'])):
        last = max(last, min(1, (len(tests) - rank) * row['p']))
        row['adj'] = last
    return tests


def mcnemar(a, b):
    require([r['id'] for r in a] == [r['id'] for r in b], 'paired IDs')
    pairs = Counter((r['passed'], s['passed']) for r, s in zip(a, b))
    u, v = pairs[True, False], pairs[False, True]
    return dict(only_first=u, only_second=v, both=pairs[True, True],
                neither=pairs[False, False], gap=u-v,
                p=min(1., 2 * sum(comb(u+v, k) for k in range(min(u, v)+1)) / 2**(u+v)))


def select(rows, **criteria):
    return [r for r in rows if all(r[k] == v for k, v in criteria.items())]


def stats(rows, width, budget):
    steps = sum(r['steps'] for r in rows)
    sec = sum(r['ns'] for r in rows) / 1e9
    hits = sum(r['hits'] for r in rows)
    req = sum(r['requested'] for r in rows)
    device = sum(r['disk_B'] for r in rows)
    return dict(n=len(rows), steps=steps, seconds=sec, rate=steps/sec,
                passed=sum(r['passed'] for r in rows), base=sum(bool(r['base']) for r in rows),
                facts=sum(r['qa'] and r['passed'] for r in rows),
                qa_n=sum(r['qa'] for r in rows), invalid=sum(bool(r['anomaly']) for r in rows),
                hit=100*hits/(steps*width), request=100*(1-req/(steps*budget)),
                req_mb=req/steps/1e6, req_gb=req/1e9, mb=device/steps/1e6, gb=device/1e9)


def relative(values, ref):
    values.update(speed=percent(values['rate'], ref['rate']),
                  wall=percent(values['seconds'], ref['seconds']),
                  saved=-percent(values['mb'], ref['mb']))
    return values


def check_rows(rows, width, sizes):
    baseline = sum(sizes.values()) * 8
    start = (94-width)//2
    expected = [8 * sizes[i] for i in range(start, start+width)]
    for r in rows:
        mask = r['mask']
        n = r['steps']
        require(len(mask) in (0, width*n) and mask.count('1') == r['hits']
                and not set(mask)-set('10'), 'mask shape')
        require(r['reservation'] == width*4*336*(4096+336)
                and r['pinned'] == 11722756096, 'memory contract')
        saved = sum(mask[i::width].count('1') * b for i, b in enumerate(expected))
        saved += r.get('cache', {}).get('saved', 0)
        require(r['disk_B'] >= r['requested'] == baseline*n-saved, 'I/O accounting')
        if 'times' in r:
            require(len(r['times']) == n and r['times'][-1] == r['ns'], 'step times')


def masks(d, f, width):
    require([r['id'] for r in d] == [r['id'] for r in f], 'free order')
    count = 0
    for a, b in zip(d, f):
        length = b['steps']*width
        require((a['mask']+'0'*length)[:length] == b['mask'], 'free positions')
        count += width * min(a['steps'], b['steps'])
    return count


def geometry(rows, width):
    """Use position-weighted means, with a separate local hit denominator."""
    last = (94+width)//2-1
    kl = [k for r in rows for k in r['kl']]
    top = [k for r in rows for k in r['match']]
    local = [h for r in rows for h in r['hits']]
    drift = [d for r in rows for d in r['drift']]
    require(len(kl) == len(top) == len(drift)+len(rows), 'prefix convention')
    for r in rows:
        require(len(r['mask']) == len(r['drift'])*width, 'audit mask width')
        require([[i//width, (94-width)//2+i%width] for i, b in enumerate(r['mask']) if b=='1']
                == [h[:2] for h in r['hits']], 'hit indices')
    curve = [avg(col) for col in zip(*drift)]
    require(len(curve) == 94, 'layer count')
    end = curve[last]
    return dict(questions=len(rows), hits=len(local), logits=len(kl), kl=avg(kl),
                max_kl=max(kl), top=100*avg(top), drift=curve,
                E=100*avg(h[7] for h in local) if local else None,
                rel=100*avg(h[5] for h in local) if local else None,
                Dlast=100*end, D16=100*curve[last+16], D93=100*curve[93],
                tail=curve[93]/end if end else None, A16=curve[last+16]/end if end else None)


def audit(rows, records, groups):
    result = {}
    for g in groups:
        result[g] = {}
        arms = sorted({r['arm'] for r in rows if r['group'] == g})
        for arm in arms:
            cohort = select(rows, group=g, arm=arm)
            parent = 'D'+arm[1:] if arm.startswith('R') else arm
            for r in cohort:
                source, = select(records, group=g, arm=parent, j=r['j'])
                require(source['mask'] == r['mask'], 'free vs audit mask')
                if parent != arm:
                    treated, = select(rows, group=g, arm=parent, j=r['j'])
                    require(r['prefix_sha'] == treated['prefix_sha'], 'teacher-forced prefix')
            result[g][arm] = geometry(cohort, int(arm[1:]) if arm[1:] else 32)
    return result


def block_test(records, config, budget):
    require(len(records) == 576, 'crossover size')
    block_values = []
    for block in config['P1b']['blocks']:
        order = block['order']
        require(order == order[::-1] and set(order[:4]) == set('ASLD'), 'crossover order')
        group = select(records, block=block['block'])
        for i, a in enumerate(order):
            require([r['j'] for r in select(group, slot=i, arm=a)] == block['ids'], 'schedule')
        values = {}
        for a in 'ASLD':
            values[a] = stats(select(group, arm=a), 32, budget)
        block_values.append(values)
    out = {}
    for metric in ['rate', 'seconds', 'mb', 'gb', 'req_mb', 'req_gb']:
        tests = {}
        for arm in 'ASL':
            d = [log(v['D'][metric]/v[arm][metric]) for v in block_values]
            tests[arm] = paired(d, metric == 'rate')
            tests[arm]['without_second'] = 100*expm1(avg(d[:1]+d[2:]))
        out[metric] = holm(tests)
    out['blocks'] = len(block_values)
    out['n'] = len(records)
    return out


def timing_window(rows, begin, stop):
    ns = steps = 0
    for r in rows:
        cum = [0]+r['times']
        left = max(begin-r['offset'], 0)
        right = min(stop-r['offset'], r['steps'])
        if right > left:
            ns += cum[right]-cum[left]
            steps += right-left
    return steps*1e9/ns


def previous(d, cfg):
    """Recompute the contextual cross-model table from the original observation units."""
    result = {}
    for model in ['30','120','235']:
        quality = d[model+'/quality']
        out = {}
        for arm in 'AB':
            if model == '30':
                prefix = '04_oracle_' if arm == 'A' else '16_continuous_'
                code = select(quality, name=prefix+'stream')
                qa = [r for r in quality if r['name'].startswith(prefix) and r['qa'] == 'True']
            elif model == '120':
                code = select(quality, stream='code')
                qa = [r for r in quality if int(r['j']) in cfg['9c']['facts']]
            else:
                code = select(quality, group='code', arm=arm)
                qa = select(quality, qa='True', arm=arm)
            require((len(code),len(qa)) == (78,24), 'historical quality')
            key = 'oracle_passed' if model == '120' and arm == 'A' else 'passed'
            out[arm] = dict(code=sum(r[key]=='True' for r in code),
                            qa=sum(r[key]=='True' for r in qa))
        if model == '235':
            def mean(key):
                return 100*sum(int(r['hits'])*float(r[key]) for r in d['235/local'] if int(r['hits'])) / sum(
                    int(r['hits']) for r in d['235/local'])
            rel, e = mean('relative'), mean('E')
        else:
            rel, e = [100*avg(c) for c in zip(*d[model+'/local'])]
        drift = d[model+'/drift']
        if model == '30':
            first, last = [avg(c) for c in zip(*drift)]
        else:
            first, last = drift[27 if model=='120' else 62], drift[-1]
        out.update(rel=rel, E=e, tail=last/first)
        for domain in ['code','nl']:
            if model == '30':
                times = [r for r in d['30/time'] if (r['schedule']=='stream') == (domain=='code')]
            else:
                times = [r for r in d[model+'/time'] if r.get('domain', r.get('group')) == domain]
            diffs = []
            for block in sorted({r['block'] for r in times}):
                by_arm = {}
                for arm in 'AB':
                    observations = select(times, block=block, arm=arm)
                    if model == '30':
                        passes = [select(observations, slot=v) for v in sorted({r['slot'] for r in observations})]
                        by_arm[arm] = avg(log(sum(int(r['steps']) for r in batch) /
                                              fsum(float(r['ms']) for r in batch)) for batch in passes)
                    else:
                        by_arm[arm] = log(sum(float(r['steps']) for r in observations) /
                                          fsum(float(r['seconds']) for r in observations))
                diffs.append(by_arm['B']-by_arm['A'])
            out[domain] = paired(diffs)['change']
        result[model] = out
    return result


def recount(directory):
    packages = read_packages(directory)
    cfg = protocols()
    primary = cfg['11']
    p2 = cfg['11_p2_amendment']
    p3 = cfg['11_p3_amendment']
    p, u, x = [packages[name] for name in ('controls','unseen','scaling')]
    layers = json_file(BASE/'packing_manifest.json')['layers']
    require(sorted(map(int, layers)) == list(range(94)), 'model depth')
    sizes = {int(k): r['record'] for k, r in layers.items() if r['ssd']}
    require(sorted(sizes)==list(range(8,86)), 'SSD layout')
    require(primary['layers'] == cfg['10']['layers']['C32'] == list(range(31,63)), 'target layers')
    experts = primary['d1']['router']
    require(experts * sum(sizes.values()) == primary['storage']['ssd_bytes'], 'expert footprint')
    budget = 8 * sum(sizes.values())
    memory = primary['reservation_B']
    require(memory == 4*len(primary['layers'])*primary['d1']['D']*
            (primary['d1']['hidden'] + primary['d1']['D']), 'fast-weight footprint')
    lo, hi = sorted(set(sizes.values()))
    bound = max(i*lo + (memory-i*lo)//hi*hi for i in range(memory//lo+1))
    results = dict(context=previous(packages['context'], cfg))
    results['system'] = dict(baseline=budget, bytes=memory, max_bytes=bound, max_pct=100*bound/budget,
        mib=memory/2**20, nssd=len(sizes), candidates=len(sizes)*experts, hidden=primary['d1']['hidden'],
        baseline_gb=budget/1e9, layers=len(layers), targets=len(primary['layers']), experts=experts,
        small_record=lo, large_record=hi,
        sketch=primary['d1']['sketch'], D=primary['d1']['D'], beta=primary['d1']['beta'],
        alpha=primary['d1']['alpha'], tau=primary['d1']['tau'], gamma=primary['d1']['gamma'],
        qd=primary['storage']['qd'], calibration=len(p['calibration']['ids']),
        selected=len(p['calibration']['opt']['keys']), calib_steps=p['calibration']['steps'])
    require(not set(primary['primary']).intersection(p['calibration']['ids']), 'calibration leakage')
    for group in [p['normal'], p['blocks'], u['normal']]:
        check_rows(group,32,sizes)
    for r in x['normal']:
        check_rows([r], int(r['arm'][1:] or 32), sizes)
    for stage, n, m in [(p,288,96),(u,256,24),(x,424,108)]:
        require(len(stage['normal'])==n and len(stage['audit'])==m, 'missing observations')
    proof, checked = {}, {}
    for r in p['normal']+p['blocks']:
        if r['arm'] in 'ASL':
            require(proof.setdefault(r['j'],r['signature'])==r['signature'], 'cache equivalence')
            checked[r['arm']] = checked.get(r['arm'],0)+r['steps']
    results['checks'] = checked
    results['test'] = block_test(p['blocks'], primary, budget)
    results['common'] = {}
    records = p['normal'] + x['normal']
    matched = 0
    for group in ['code','nl']:
        out = results['common'][group] = {}
        for arm in [*'ASLDZFNWI','D40','F40','D48','F48']:
            rr = select(records, group=group, arm=arm)
            require([r['j'] for r in rr] == primary[group], 'common order '+arm)
            v = stats(rr, int(arm[1:] or 32), budget)
            out[arm] = relative(v, out.get('A', v))
        for n in (32,40,48):
            suffix = str(n) if n>32 else ''
            d = select(records, group=group, arm='D'+suffix)
            f = select(records, group=group, arm='F'+suffix)
            matched += masks(d, f, n)
            out['pair'+str(n)] = mcnemar(d,f)
    results['p1'] = audit(p['audit'],p['normal'],('code','nl'))
    results['p3'] = audit(x['audit'],records,('code','nl'))
    for arm in ('D','R'):
        for r in select(x['audit'], arm=arm):
            require(r in p['audit'], 'P1 vs P3 replay')
    for arm in ('D','N','W','I','D40','D48'):
        require({r['j'] for r in x['audit'] if r['arm']==arm}==set(p3['audit']), 'P3 cohort')
    results['timing'] = stats(select(records,arm='T40'),40,budget)
    results['p2'] = audit(u['audit'], u['normal'], ('HE','GS'))
    for key, universe in [('HE', [f'HumanEval/{i}' for i in range(164)]),
                          ('GS', list(map(str, range(1319))))]:
        stream = p2['streams'][key]
        order = sorted(universe, key=lambda k: (digest(('110235:'+k).encode()),k))
        ids = stream['ids']
        require(order[:len(ids)]==ids, 'public stream ordering')
        require({r['j'] for r in select(u['audit'],group=key)}==set(stream['audit_j']), 'P2 audit')
        out = results[key] = {}
        recs = {}
        for arm in stream['arms']:
            rr = recs[arm] = select(u['normal'], arm=arm, group=key)
            require([r['id'] for r in rr] == ids, 'benchmark IDs')
            cursor = 0
            for r in rr:
                require(r['offset']==cursor, 'step continuity')
                cursor += r['steps']
            s = stats(rr,32,budget)
            for label, i, j in [('cold',0,100),('warm',100,cursor)]:
                speed = timing_window(rr,i,j)
                s[label] = percent(speed, timing_window(recs['A'], i, 10**9 if label=='warm' else j))
            out[arm] = relative(s, out.get('A', s))
        out['paired'] = mcnemar(recs['D'],recs['A'])
        if key == 'HE':
            matched += masks(recs['D'],recs['F'],32)
            out['zero'] = mcnemar(recs['D'],recs['F'])
            wins = sum(a['passed'] and d['passed'] and not f['passed']
                       for a,d,f in zip(recs['A'],recs['D'],recs['F']))
            losses = sum(a['passed'] and f['passed'] and not d['passed']
                         for a,d,f in zip(recs['A'],recs['D'],recs['F']))
            out['conditional_p'] = sum(comb(wins+losses,k) for k in range(wins,wins+losses+1))/2**(wins+losses)
            paired_geo = results['p2']['HE']
            out['zero_joint'] = ((out['zero']['gap'] >= 4 or out['conditional_p'] < 0.05)
                                 and paired_geo['D']['kl'] <= 0.5*paired_geo['R']['kl']
                                 and paired_geo['D']['E'] < 10)
            subset = results['tiebreak'] = {}
            h, z = select(records,arm='H40'), select(records,arm='Z40')
            require([r['id'] for r in h]==p3['he']['ids']==ids[:32], 'conditional set')
            matched += masks(h,z,40)
            for tag, subset_rows in [('A',recs['A'][:32]), ('D',h), ('F',z)]:
                subset[tag] = stats(subset_rows,32 if tag=='A' else 40,budget)
            subset['pair'] = mcnemar(h,z)
        else:
            late = [
                r for r in u['audit'] if r['group']=='GS' and r['j'] in stream['audit_j'][2:]]
            out['late'] = geometry(late,32)
            out['shrank'] = sum(geometry([r],32)['tail']<1 for r in late)
    results['matched'] = matched
    for a in ['p1','p3','p2']:
        g = results[a]['HE' if a=='p2' else 'code']
        g['kl_reduction'] = -percent(g['D']['kl'], g['R']['kl'])
    g = results['p3']['code']
    results['outlier'] = max(sum(r['kl']) for r in select(x['audit'], group='code',arm='D48')) * 100 / (
        g['D48']['kl']*g['D48']['logits'])
    trace = x['trace']
    require(len(trace)==g['D']['hits'], 'matched-update denominator')
    results['trace'] = dict(n=len(trace),
        D=avg(0.01*r['v2']/r['den'] for r in trace),
        I=avg(0.005*(672-r['pre']) for r in trace), W=avg(0.0005*(672-r['pre']) for r in trace))
    mon = x['monitor']
    trials = [r['delta']-r['request'] for r in x['trials']]
    results['monitor'] = dict(windows=len(mon), trials=len(trials), exact=trials.count(0),
        short=sum(x<0 for x in trials), resident=sum(int(r['valid'])==2862000 and int(r['pad'])==1 for r in mon),
        nvml=max(int(r['nvml']) for r in mon)/2**30, pages=sum(int(r['pages_out']) for r in mon),
        faults=sum(int(r['hf']) for r in mon), writes=sum(int(r['pid_write']) for r in mon))
    observer = p['observer']
    result = results['monitor']
    result.update(observer=percent(avg(r['seconds'] for r in observer if r['on']),
                                   avg(r['seconds'] for r in observer if not r['on'])),
                  pinned=p['normal'][0]['pinned']/2**30,
                  disk_writes=sum(int(r['drive_write']) for r in mon))
    first, = p['incidents']
    second, = u['incidents']
    require(first['matches'] and {'mask','generated','post_sha'} <= set(second['identical_fields']),
            'recovery evidence')
    result.update(first=first['bad_valid'], second=second['valid_first'], pages_target=first['retry_valid'])
    require(first['retry_valid']==second['valid_last'], 'resident count')
    levels = {}
    gate = p3['gate']
    for n in (40,48):
        key = 'D'+str(n)
        system = results['common']
        levels[n] = (system['code'][key]['passed']>=gate['min_code']
            and system['nl'][key]['facts']>=gate['min_factual']
            and sum(system[domain][key]['invalid'] for domain in system)<=gate['max_abnormal']
            and g[key]['kl']<=gate['max_code_kl'] and g[key]['top']>=100*gate['min_code_top1'])
    require(levels[40], '48-layer branch not authorized')
    selected = max(n for n, good in levels.items() if good)
    depth = str(selected)
    code = results['common']['code']
    trigger = code['pair'+depth]['gap'] < 3 and code['F'+depth]['passed'] >= 33
    require(trigger, 'additional HumanEval+ branch not authorized')
    tie = results['tiebreak']
    floor = tie['A']['passed'] - 2
    expansion_gap = code['pair'+depth]['gap']
    free_ok = (code['F'+depth]['passed'] >= gate['min_code']
               and system['nl']['F'+depth]['facts'] >= gate['min_factual']
               and all(not r['F'+depth]['invalid'] for r in system.values()))
    he_pass = {tag: tie[tag]['passed']>=floor and not tie[tag]['invalid'] for tag in ['D','F']}
    crossing = he_pass['D'] and not he_pass['F']
    require(selected == 40, 'follow-up depth differs from recorded H40/Z40 cohort')
    primary_signal = code['D'+depth]['speed'] > 0 and (expansion_gap >= 4 or not free_ok)
    conditional_signal = he_pass['D'] and (crossing or tie['pair']['gap']>=4)
    support = [name for name, ok in [('common',primary_signal),('HE'+depth,conditional_signal)] if ok]
    results['decision'] = dict(depth=selected, gate40=levels[40], gate48=levels[48],
        follow_up=trigger, crossing=crossing, scenario_A_evidence=support,
        floor=floor, max_kl=gate['max_code_kl'], min_top=100*gate['min_code_top1'])
    results['depths'] = {str(n):dict(mib=n*4*336*(4096+336)/2**20,
                                      first=(94-n)//2, last=(94+n)//2-1) for n in (32,40,48)}
    results['limits'] = dict(code=gate['min_code'],qa=gate['min_factual'],
                             ncode=gate['denominators'][0], nfact=gate['denominators'][1])
    results['system'].update(context=cfg['10']['evaluation']['context'],
                             cap=cfg['10']['evaluation']['max_new_tokens'])
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('release', type=Path)
    print(json.dumps(recount(parser.parse_args().release), ensure_ascii=True,
                     allow_nan=False, indent=2, sort_keys=True))
