"""Counterfactual replay of 2LP family choices, including every pilot's cost.

No full relations are saved. This measures the dimension after eliminating
large primes. It cannot construct a matrix, extract a factor or predict time.
"""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import random
import re
import statistics

PILOT, FAMILY, GROUP = 256, 2048, 16
REPEATS = 99
MIN_GAIN = 1.15


def require(condition, message):
    if not condition:
        raise ValueError(message)


def eliminate(edges):
    # The distinguished vertex 1 represents absence of a large prime.
    # Every forest edge raises incidence rank by one, every other edge
    # (including a loop) increases the dimension of the kernel by one.
    parent = {}

    def find(x):
        if x not in parent:
            parent[x] = x
        while x != parent[x]:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    rank = count = 0
    for a, b in edges:
        count += 1
        u, v = find(a), find(b)
        if u != v:
            parent[u] = v
            rank += 1
    return dict(originals=count, rank=rank, lp_free=count-rank)


def parse(text, interrupted):
    ceiling = re.findall(r'^# siqs mult .*pmax (\d+)', text, re.M)
    require(len(ceiling) == 1 and '# siqs 2-LP, policy [311-330], q 12, FB 62334,' in text,
            'Expected the 2LP development configuration')
    bound = int(ceiling[0])
    families, checks = [], []
    pilot = count = 0
    current = []
    for line in text.splitlines():
        progress = re.search(r'(\d+)/(\d+) LP-free, (\d+) orig, (\d+) polys\.', line)
        if progress and interrupted:
            useful, target, originals, polys = map(int, progress.groups())
            require(len(current) == count and len(families)*FAMILY == polys, 'Wrong boundary')
            check = eliminate(e for _, edges in families for e in edges)
            require(check['originals'] == originals and check['lp_free'] == useful,
                    'Graph disagrees with progress report')
            checks.append(dict(**check, polynomials=polys, target=target))
            if len(families) >= 288:
                break
        elif line.startswith('# pilot '):
            require(len(current) == count, 'Incomplete previous family')
            pilot, count = map(int, line.split()[2:])
            require(0 <= pilot <= count, 'Invalid pilot split')
            current = []
            families.append((pilot, current))
        elif line.startswith('# edge '):
            a, b = map(int, line.split()[2:])
            require(len(current) < count and all(p == 1 or p > bound for p in (a, b)),
                    'Invalid LP endpoint or family boundary')
            current.append((a, b))
    if interrupted:
        require(len(checks) >= 1 and len(families) >= 288, 'No suitable exact progress record')
        families = families[:288]
    else:
        header = re.findall(r'^# cafa prefix (\d+) (\d+) (\d+) (\d+)', text, re.M)
        ranks = re.findall(r'^# siqs LP combination rank (\d+) across', text, re.M)
        require(len(header) == len(ranks) == 1 and 'work limit reached' in text,
                'Expected one capped run')
        polys, originals, useful, target = map(int, header[0])
        require(len(current) == count and len(families) == 512 and polys == 512*FAMILY,
                'Incomplete trace')
        check = eliminate(e for _, edges in families for e in edges)
        require(check == dict(originals=originals, rank=int(ranks[0]), lp_free=useful),
                'Trace does not reproduce the backend graph')
        checks.append(dict(**check, polynomials=polys, target=target))
    return [(edges[:n], edges[n:]) for n, edges in families], bound, checks


def score(edges, bound):
    # Heuristic only. Repeated divisibility by p is rarer as p increases.
    # Integer weights avoid sensitivity to the order of floating-point sums.
    return sum((1 << 40) * bound**2 // (max(a, bound) * max(b, bound)) for a, b in edges)


def pilot_key(family):
    # Remove dependence on the order in which asynchronous workers finished.
    return sha256(repr(family[0]).encode('ascii')).digest()


def compact(groups, bound):
    # Repeatedly remove leaf edges. A cycle in ANY subset of the trace
    # must lie in its 2-core. Retain full original counts and pilot scores.
    groups = sorted(groups, key=pilot_key)
    require(len(set(map(pilot_key, groups))) == len(groups), 'Duplicate pilot key')
    parts = [part for group in groups for part in group]
    edges = [e for part in parts for e in part]
    adj = {}
    for i, (a, b) in enumerate(edges):
        if a != b:
            for x in (a, b):
                adj.setdefault(x, set()).add(i)
    queue = [x for x in adj if len(adj[x]) == 1]
    deleted = set()
    for x in queue:
        if not adj[x]:
            continue
        i = adj[x].pop()
        deleted.add(i)
        a, b = edges[i]
        y = a if x == b else b
        adj[y].remove(i)
        if len(adj[y]) == 1:
            queue.append(y)
    labels = {}
    rows = []
    offset = 0
    for part in parts:
        loops = sum(a == b for a, b in part)
        core = [[labels.setdefault(v, len(labels)) for v in pair]
                for i, pair in enumerate(part, offset) if i not in deleted and pair[0] != pair[1]]
        rows.append([len(part), score(part, bound), loops, core])
        offset += len(part)
    require(measure(rows) == eliminate(edges), 'Pruning changed the cycle dimension')
    return [[x, y] for x, y in zip(rows[::2], rows[1::2])]


def measure(parts):
    parts = list(parts)
    total = sum(part[0] for part in parts)
    cycles = sum(part[2] for part in parts) + eliminate(e for part in parts for e in part[3])['lp_free']
    return dict(originals=total, rank=total-cycles, lp_free=cycles)


def select(blocks, rng=None):
    chosen = []
    for block in blocks:
        pilots = [f[0] for f in block]
        if rng is None:
            keep = sorted(range(GROUP), key=lambda i: -pilots[i][1])[:GROUP//2]
        else:
            keep = rng.sample(range(GROUP), GROUP//2)
        chosen.extend(pilots)
        chosen.extend(block[i][1] for i in keep)
    return measure(chosen)


def optimistic_bound(blocks):
    """Maximum possible LP-free count is at most this value for any selector.

    Adding edges to a larger graph can only increase their cycle contribution.
    Credit each tail as if every other tail were present, then keep the eight
    largest credits per group. Shared cycles can be counted more than once.
    """
    families = [f for block in blocks for f in block]
    pilots = [f[0] for f in families]
    tails = [f[1] for f in families]
    full = measure(pilots+tails)['lp_free']
    bound = measure(pilots)['lp_free']
    for start in range(0, len(tails), GROUP):
        credits = [full-measure(pilots+tails[:i]+tails[i+1:])['lp_free']
                   for i in range(start, start+GROUP)]
        bound += sum(sorted(credits, reverse=True)[:GROUP//2])
    return min(bound, full)


def evaluate(families, seed):
    require(len(families) % GROUP == 0 and len(families) >= GROUP, 'Incomplete groups')
    blocks = [families[i:i+GROUP] for i in range(0, len(families), GROUP)]
    budget = GROUP*PILOT + (GROUP//2)*(FAMILY-PILOT)
    require(budget % FAMILY == 0, 'Unequal work')
    ordinary = measure(part for block in blocks for f in block[:budget//FAMILY] for part in f)
    selected = select(blocks)
    rng = random.Random(seed)
    sample = sorted(select(blocks, rng)['lp_free'] for _ in range(REPEATS))
    median = statistics.median(sample)
    require(min(median, ordinary['lp_free']) > 0, 'Insufficient cycles for a comparison')
    upper = optimistic_bound(blocks)
    require(upper >= max(selected['lp_free'], sample[-1]), 'Invalid selection bound')
    gain = selected['lp_free']/max(median, ordinary['lp_free'])
    pilot_scores, tail_scores = zip(*[(x[1], y[1]) for x, y in families])
    return dict(polynomials_per_policy=len(blocks)*budget, families=len(families),
                pilot_tail_correlation=statistics.correlation(pilot_scores, tail_scores),
                ordinary=ordinary, selected=selected, random_seed=seed,
                upper_lp_free=upper, upper_over_ordinary=upper/ordinary['lp_free'],
                random_lp_free=dict(replays=REPEATS, median=median, p95=sample[94],
                                    at_least_selected=sum(x >= selected['lp_free'] for x in sample)),
                selected_over_stronger_baseline=gain,
                advance=gain >= MIN_GAIN and selected['lp_free'] > sample[94])


def extract(raw, interrupted):
    groups, bound, checks = parse(raw.decode(), interrupted)
    return dict(interrupted=interrupted, log_sha256=sha256(raw).hexdigest(),
                engine_crosschecks=checks, pmax=bound, families=compact(groups, bound))


def replay(record):
    groups = record['families']
    require(len(groups) == (288 if record['interrupted'] else 512), 'Wrong sample size')
    half = len(groups)//2
    halves = [evaluate(groups[i:i+half], 320+i) for i in (0, half)]
    return dict(kind='offline graph replay', exploratory=record['interrupted'],
                log_sha256=record['log_sha256'], engine_crosschecks=record['engine_crosschecks'],
                analysis_counts=measure(part for group in groups for part in group), halves=halves,
                advance_to_online=not record['interrupted'] and all(h['advance'] for h in halves))


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--interrupted', action='store_true', help='Use only the audited early sample')
    parser.add_argument('--export', type=Path, help='Export anonymized graph for offline replay')
    args = parser.parse_args()
    if args.source.suffix == '.json':
        record = json.loads(args.source.read_text())
    else:
        record = extract(args.source.read_bytes(), args.interrupted)
    if args.export:
        with args.export.open('x') as out:
            out.write(json.dumps(record, separators=(',', ':')) + '\n')
    print(json.dumps(replay(record), indent=2))
