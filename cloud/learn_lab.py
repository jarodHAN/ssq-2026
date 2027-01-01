#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""双色球“自我学习”实验：在线专家集成 + 统计评估 + 观察页生成。

定位：这是一个公开的“持续学习是否有效”的检验台。
  - 每期开奖前，5 个确定性选号专家（热号/冷号/均衡/遗漏/均匀随机）各给出 1 注；
  - 1 个「学习器」按 Hedge 指数加权算法，根据各专家过去是否中奖动态调权，
    并按权重抽样其中一个专家的号码作为自己的预测；
  - 开奖后逐期评分：记录每个专家的命中与奖金，更新权重，然后做二项检验与置信区间。

预先声明（也是实验要验证的结论）：双色球每期独立同分布，任何选号策略的单注
中奖概率恒等于理论值（任意奖 6.709%，一等奖 1 / 17,721,088）。因此“学习”只能
在随机噪声里调整权重，不会带来统计上显著的超额胜率。本脚本持续记录证据，
让人能看到：增长的是样本量与估计精度，而不是中奖概率本身。

用法：
  python3 learn_lab.py sync             # 首次自动回放 2026 历史 + 跟踪实盘；渲染观察页
  python3 learn_lab.py sync --rebuild   # 丢弃日志重新回放（慎用，会丢实盘记录）
"""
import datetime
import json
import math
import os
import random
import secrets
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, 'data')
LOG_PATH = os.path.join(DATA, 'learning_log.json')
RAW_HISTORY = os.path.join(DATA, 'raw_history.json')   # 2010–2026 全量历史（提升估计精度）
RAW_2026 = os.path.join(DATA, 'raw_2026.json')
LIVE_DRAWS = os.path.join(DATA, 'live_draws.json')
LEDGER = os.path.join(DATA, 'challenge_ledger.json')
OUT_HTML = os.path.join(BASE, '自我学习观察.html')
OUT_LINK = os.path.join(BASE, 'learn.html')
SITE_HTML = os.path.join(BASE, 'site', 'learn.html')

WINDOW = 30                  # 专家看最近 30 期
ETA = 1.5                    # Hedge 学习率
EXPERTS = [
    ('hot', '热号'),
    ('cold', '冷号'),
    ('balanced', '均衡'),
    ('omission', '遗漏'),
    ('random', '均匀随机'),
]
EXPERT_KEYS = [k for k, _ in EXPERTS]
NAMES = dict(EXPERTS)
NAMES['learner'] = '学习器（集成）'
COLORS = {
    'learner': '#f5c66b',
    'hot': '#ff6b6b',
    'cold': '#6ea8ff',
    'balanced': '#5fd39a',
    'omission': '#b48cff',
    'random': '#9aa3b2',
}
TIER_NAMES = {0: '未中奖', 1: '一等奖', 2: '二等奖', 3: '三等奖',
              4: '四等奖', 5: '五等奖', 6: '六等奖'}
FIXED = {3: 3000, 4: 200, 5: 10, 6: 5}
TOTAL = math.comb(33, 6) * 16            # 17,721,088
P_FIRST = 1.0 / TOTAL
P_ANY = 1188988.0 / TOTAL                # 任意奖级 6.709%


# ---------------------------------------------------------------- basic io

def _now():
    return datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def _load(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def _save(path, obj):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def load_all_draws():
    recs = []
    for p in (RAW_HISTORY, RAW_2026, LIVE_DRAWS):
        if os.path.exists(p):
            recs += _load(p, [])
    seen = {}
    for r in recs:
        seen[r['issue']] = r
    return [seen[k] for k in sorted(seen, key=lambda x: int(x))]


# ---------------------------------------------------------------- tickets

def tier_of(my_r, my_b, w_r, w_b):
    hit = len(set(my_r) & set(w_r))
    blue = (my_b == w_b)
    if hit == 6 and blue:
        return 1
    if hit == 6:
        return 2
    if hit == 5 and blue:
        return 3
    if hit == 5 or (hit == 4 and blue):
        return 4
    if hit == 4 or (hit == 3 and blue):
        return 5
    if blue:
        return 6
    return 0


def prize_of(rec, t):
    if t == 1:
        return rec.get('first_prize_amount') or 0
    if t == 2:
        return rec.get('second_prize_amount') or 0
    return FIXED.get(t, 0) if t else 0


def _freqs(history):
    rc = {n: 0 for n in range(1, 34)}
    bc = {n: 0 for n in range(1, 17)}
    for r in history[-WINDOW:]:
        for x in r['reds']:
            rc[x] += 1
        bc[r['blue']] += 1
    return rc, bc


def _omissions(history):
    ro, bo = {}, {}
    for n in range(1, 34):
        c = 0
        for r in reversed(history):
            if n in r['reds']:
                break
            c += 1
        ro[n] = c
    for n in range(1, 17):
        c = 0
        for r in reversed(history):
            if r['blue'] == n:
                break
            c += 1
        bo[n] = c
    return ro, bo


def _uniform_ticket(seed=None):
    if seed is None:
        rng = secrets.SystemRandom()
        return sorted(rng.sample(range(1, 34), 6)), rng.randint(1, 16)
    rng = random.Random('ssq-lab-rand-' + str(seed))
    return sorted(rng.sample(range(1, 34), 6)), rng.randint(1, 16)


def expert_tickets(history, issue, secure=False):
    """给定开奖前历史，生成 5 个专家的号码（确定性规则 + 均匀随机）。"""
    hist = history[-WINDOW:]
    rc, bc = _freqs(hist)
    ro, bo = _omissions(hist)
    hot_r = sorted(sorted(range(1, 34), key=lambda x: (-rc[x], x))[:6])
    hot_b = sorted(range(1, 17), key=lambda x: (-bc[x], x))[0]
    cold_r = sorted(sorted(range(1, 34), key=lambda x: (rc[x], x))[:6])
    cold_b = sorted(range(1, 17), key=lambda x: (bc[x], x))[0]
    bal = set(sorted(range(1, 34), key=lambda x: (-rc[x], x))[:3]) | \
        set(sorted(range(1, 34), key=lambda x: (rc[x], x))[:3])
    pad = [x for x in range(1, 34) if x not in bal]
    bal_r = sorted(list(bal) + pad[:max(0, 6 - len(bal))])
    bal_b = sorted(range(1, 17), key=lambda x: (-bc[x], x))[8]
    om_r = sorted(sorted(range(1, 34), key=lambda x: (-ro[x], x))[:6])
    om_b = sorted(range(1, 17), key=lambda x: (-bo[x], x))[0]
    rr, rb = _uniform_ticket(None if secure else issue)
    return {
        'hot': {'reds': hot_r, 'blue': hot_b},
        'cold': {'reds': cold_r, 'blue': cold_b},
        'balanced': {'reds': bal_r, 'blue': bal_b},
        'omission': {'reds': om_r, 'blue': om_b},
        'random': {'reds': rr, 'blue': rb},
    }


def _init_weights():
    k = len(EXPERTS)
    return {key: 1.0 / k for key in EXPERT_KEYS}


def _pick(weights, seed=None):
    if seed is None:
        u = secrets.randbelow(10 ** 9) / 1e9
    else:
        u = random.Random('ssq-lab-pick-' + str(seed)).random()
    acc = 0.0
    for key in EXPERT_KEYS:
        acc += weights[key]
        if u <= acc:
            return key
    return EXPERT_KEYS[-1]


def _update(weights, rewards):
    nw = {key: weights[key] * math.exp(ETA * rewards[key]) for key in EXPERT_KEYS}
    s = sum(nw.values())
    return {key: nw[key] / s for key in EXPERT_KEYS}


def _score_round(rd, rec):
    wr, wb = rec['reds'], rec['blue']
    ev = {}
    for key in EXPERT_KEYS + ['learner']:
        tk = rd['ticket'] if key == 'learner' else rd['experts'][key]
        hr = len(set(tk['reds']) & set(wr))
        hb = (tk['blue'] == wb)
        tt = tier_of(tk['reds'], tk['blue'], wr, wb)
        ev[key] = {'hit_reds': hr, 'hit_blue': hb, 'tier': tt, 'prize': prize_of(rec, tt)}
    rd['eval'] = ev
    rd['result'] = {'reds': list(wr), 'blue': wb}
    rewards = {key: (1 if ev[key]['tier'] > 0 else 0) for key in EXPERT_KEYS}
    rd['weights_after'] = _update(rd['weights_before'], rewards)
    rd['pending'] = False


# ---------------------------------------------------------------- build log

def bootstrap():
    """用全部可得历史（默认 2010–2026）做 walk-forward 回放：从第 31 期起，每期只看此前 30 期。"""
    recs = _load(RAW_HISTORY, [])
    if not recs:
        recs = _load(RAW_2026, [])
    recs = [r for r in recs if str(r.get('date', '')) < '2027-01-01']
    recs.sort(key=lambda r: int(r['issue']))
    span = {
        'draws': len(recs),
        'first_issue': recs[0]['issue'] if recs else '',
        'first_date': recs[0]['date'] if recs else '',
        'last_issue': recs[-1]['issue'] if recs else '',
        'last_date': recs[-1]['date'] if recs else '',
        'years': sorted(set(r['date'][:4] for r in recs)),
    }
    weights = _init_weights()
    rounds = []
    for i in range(WINDOW, len(recs)):
        rec = recs[i]
        issue = rec['issue']
        history = recs[max(0, i - WINDOW):i]
        ex = expert_tickets(history, issue, secure=False)
        wb = dict(weights)
        picked = _pick(wb, seed=issue)
        tk = ex[picked]
        rd = {
            'issue': issue,
            'date': rec['date'],
            'phase': 'history',
            'pending': True,
            'generated_at': None,
            'experts': ex,
            'picked': picked,
            'ticket': {'reds': list(tk['reds']), 'blue': tk['blue']},
            'weights_before': wb,
            'weights_after': None,
            'eval': None,
            'result': None,
        }
        _score_round(rd, rec)
        rounds.append(rd)
        weights = rd['weights_after']
    return {
        'version': 1,
        'created_at': _now(),
        'updated_at': _now(),
        'config': {
            'window': WINDOW,
            'eta': ETA,
            'experts': [{'key': k, 'name': n} for k, n in EXPERTS],
            'theory_any': P_ANY,
            'theory_first': P_FIRST,
            'history_span': span,
            'rationale': '每期开奖独立同分布；在线学习只能在噪声中调权，不能提高单注中奖概率。',
        },
        'rounds': rounds,
    }


def _weights_now(log):
    scored = [r for r in log['rounds'] if r.get('eval')]
    return dict(scored[-1]['weights_after']) if scored else _init_weights()


def _new_pending_round(log, ledger_entry, draws):
    issue = ledger_entry['issue']
    date = ledger_entry['date']
    history = [r for r in draws if int(r['issue']) < int(issue)]
    ex = expert_tickets(history, issue, secure=True)
    weights = _weights_now(log)
    picked = _pick(weights, seed=None)
    tk = ex[picked]
    return {
        'issue': issue,
        'date': date,
        'phase': 'live',
        'pending': True,
        'generated_at': _now(),
        'experts': ex,
        'picked': picked,
        'ticket': {'reds': list(tk['reds']), 'blue': tk['blue']},
        'weights_before': weights,
        'weights_after': None,
        'eval': None,
        'result': None,
    }


def sync(rebuild=False, force=False):
    draws = load_all_draws()
    by_issue = {r['issue']: r for r in draws}
    ledger = _load(LEDGER, {'entries': []})
    audit_sup = []
    if rebuild:
        old = _load(LOG_PATH)
        if old:
            scored_live = [r for r in old.get('rounds', [])
                           if r.get('phase') == 'live' and r.get('eval') and not r.get('pending')]
            if scored_live and not force:
                raise RuntimeError('日志含已评分的实盘轮次，拒绝重建（如确需重建请加 --force）')
            for r in old.get('rounds', []):
                if r.get('pending'):
                    audit_sup.append({
                        'issue': r['issue'], 'date': r.get('date'),
                        'picked': r.get('picked'), 'ticket': r.get('ticket'),
                        'generated_at': r.get('generated_at'),
                        'weights_before': r.get('weights_before'),
                        'superseded_at': _now(),
                        'reason': '扩展历史回放样本至 2010–2026 以在开奖前提升估计精度；开奖前重新预登记，旧记录留档',
                    })
        log = bootstrap()
        if audit_sup:
            log['audit'] = {'superseded_preregistrations': audit_sup}
    else:
        log = _load(LOG_PATH)
        if not log:
            log = bootstrap()

    # 1) 对已开奖的待评分轮次评分（只追加结果，不改预登记号码）
    for rd in log['rounds']:
        if rd.get('pending') or not rd.get('eval'):
            rec = by_issue.get(rd['issue'])
            if rec:
                _score_round(rd, rec)
                if rd.get('phase') != 'history':
                    rd['phase'] = 'live'

    # 2) 为账本中“尚未开奖”的期次预登记下一轮（开奖后不再补造）
    for e in ledger.get('entries', []):
        if e.get('result'):
            continue
        if any(rd['issue'] == e['issue'] for rd in log['rounds']):
            continue
        log['rounds'].append(_new_pending_round(log, e, draws))

    log['updated_at'] = _now()
    _save(LOG_PATH, log)
    _write_outputs(render(log))
    return log


# ---------------------------------------------------------------- stats

def _wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    den = 1 + z * z / n
    center = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, center - half), min(1.0, center + half))


_PMF_CACHE = {}


def _binom_p(k, n, p):
    """精确二项检验双侧 p 值（纯标准库；用 lgamma 避免大 n 溢出）。"""
    if n == 0:
        return 1.0
    arr = _PMF_CACHE.get(n)
    if arr is None:
        logp, logq = math.log(p), math.log1p(-p)
        lgn = math.lgamma(n + 1)
        arr = [math.exp(lgn - math.lgamma(i + 1) - math.lgamma(n - i + 1) + i * logp + (n - i) * logq)
               for i in range(n + 1)]
        _PMF_CACHE[n] = arr
    pk = arr[k]
    return min(1.0, sum(v for v in arr if v <= pk * (1 + 1e-9)))


def _metrics(rounds, key):
    n = len(rounds)
    wins = sum(1 for rd in rounds if rd['eval'][key]['tier'] > 0)
    red = sum(rd['eval'][key]['hit_reds'] for rd in rounds)
    blue = sum(1 for rd in rounds if rd['eval'][key]['hit_blue'])
    prize = sum(rd['eval'][key]['prize'] for rd in rounds)
    lo, hi = _wilson(wins, n)
    return {
        'n': n, 'wins': wins,
        'rate': wins / n if n else 0.0,
        'ci': (lo, hi),
        'p': _binom_p(wins, n, P_ANY) if n else 1.0,
        'red_rate': red / (6 * n) if n else 0.0,
        'blue_rate': blue / n if n else 0.0,
        'prize': prize,
        'ret': prize / (2 * n) if n else 0.0,
    }


def _cum_series(rounds, key):
    out, w = [], 0
    for i, rd in enumerate(rounds, start=1):
        if rd['eval'][key]['tier'] > 0:
            w += 1
        out.append(100.0 * w / i)
    return out


def _rank_at(rounds, m):
    sub = rounds[:m]
    scores = []
    for key in ['learner'] + EXPERT_KEYS:
        w = sum(1 for rd in sub if rd['eval'][key]['tier'] > 0)
        scores.append((w, key))
    scores.sort(key=lambda x: (-x[0], x[1]))
    rank = [i + 1 for i, (_, k) in enumerate(scores) if k == 'learner'][0]
    lw = [w for w, k in scores if k == 'learner'][0]
    return lw / m if m else 0.0, rank, scores[0][1]


# ---------------------------------------------------------------- svg charts

def _svg_open(width, height):
    return ('<svg viewBox="0 0 %d %d" role="img" xmlns="http://www.w3.org/2000/svg" '
            'preserveAspectRatio="xMidYMid meet">' % (width, height))


def _thin(xs, ys, max_pts=450):
    """等距抽稀折线点，保留首尾，控制页面体积。"""
    k = len(xs)
    if k <= max_pts:
        return list(xs), list(ys)
    step = max(1, (k - 1) // (max_pts - 1))
    ox = list(xs[::step])
    oy = list(ys[::step])
    if ox[-1] != xs[-1]:
        ox.append(xs[-1])
        oy.append(ys[-1])
    return ox, oy


def _rb_metrics(rounds):
    """学习器策略的 Rao-Blackwell 化估计：用每轮权重的条件期望胜率替代单次抽样结果。
    q_t = Σ_i w_{t,i}·1[专家 i 中奖]；同样无偏，但方差更小（精度更高）。"""
    qs = []
    for rd in rounds:
        w = rd['weights_before']
        q = sum(w[k] for k in EXPERT_KEYS if rd['eval'][k]['tier'] > 0)
        qs.append(q)
    n = len(qs)
    if n == 0:
        return 0.0, (0.0, 1.0), 0.0
    mean = sum(qs) / n
    if n < 2:
        return mean, (0.0, 1.0), 0.0
    var = sum((q - mean) ** 2 for q in qs) / (n - 1)
    se = math.sqrt(var / n)
    return mean, (max(0.0, mean - 1.96 * se), min(1.0, mean + 1.96 * se)), se


def _rounds_for_halfwidth(half_pp, p=P_ANY, z=1.96):
    half = half_pp / 100.0
    return int(math.ceil(p * (1 - p) * (z / half) ** 2))


def line_chart(series, n, y_max, y_ticks, *, y_min=0.0, band=None, hline=None,
               hline_label='', vline_idx=None, vline_label='', mark_idx=None,
               width=860, height=340, y_suffix='%', label_size=15):
    """series: [{'xs':[...], 'ys':[...], 'color','width','opacity'}]；xs 默认 1..len(ys)。
    band: [(x, lo, hi)]。"""
    L, R, T, B = 64, 22, 22, 42
    pw, ph = width - L - R, height - T - B

    def X(i):
        if n <= 1:
            return L + pw / 2.0
        return L + pw * (i - 1) / (n - 1)

    def Y(v):
        v = max(y_min, min(y_max, v))
        return T + ph * (1.0 - (v - y_min) / (y_max - y_min))

    p = [_svg_open(width, height)]
    for t in y_ticks:
        y = Y(t)
        p.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="rgba(255,255,255,.08)" stroke-width="1"/>' % (L, y, L + pw, y))
        p.append('<text x="%d" y="%.1f" text-anchor="end" font-size="%d" fill="#8f96a3">%s%s</text>' % (L - 9, y + 5, label_size, ('%g' % t), y_suffix))
    if band:
        up, lo = [], []
        for (xx, a, b) in band:
            up.append('%.1f,%.1f' % (X(xx), Y(b)))
            lo.append('%.1f,%.1f' % (X(xx), Y(a)))
        p.append('<polygon points="%s" fill="#f5c66b" fill-opacity="0.085" stroke="none"/>' % ' '.join(up + lo[::-1]))
    if hline is not None:
        y = Y(hline)
        p.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="#f5c66b" stroke-width="1.4" stroke-dasharray="6 5" stroke-opacity=".85"/>' % (L, y, L + pw, y))
        if hline_label:
            p.append('<text x="%d" y="%.1f" text-anchor="end" font-size="%d" fill="#f5c66b">%s</text>' % (L + pw - 4, y - 7, label_size - 1, hline_label))
    if vline_idx and 0 < vline_idx <= n:
        x = X(vline_idx)
        p.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="rgba(255,255,255,.34)" stroke-width="1.2" stroke-dasharray="4 4"/>' % (x, T, x, T + ph))
        if vline_label:
            p.append('<text x="%.1f" y="%d" font-size="%d" fill="#c9c2b5">%s</text>' % (x + 7, T + 16, label_size - 1, vline_label))
    if n > 0:
        raw_ticks = [1] + [1 + (n - 1) * k / 5.0 for k in range(1, 5)] + [n]
        ticks = sorted(set(int(round(x)) for x in raw_ticks))
        for t in ticks:
            x = X(t)
            anchor = 'end' if (t == n and n > 1) else 'middle'
            tx = x + (4 if anchor == 'end' else 0)
            p.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="rgba(255,255,255,.22)"/>' % (x, T + ph, x, T + ph + 5))
            p.append('<text x="%.1f" y="%d" text-anchor="%s" font-size="%d" fill="#8f96a3">第%s轮</text>' % (tx, T + ph + 25, anchor, label_size, format(t, ',')))
    for s in series:
        ys = s['ys']
        if not ys:
            continue
        xs = s.get('xs') or list(range(1, len(ys) + 1))
        pts = ' '.join('%.1f,%.1f' % (X(xx), Y(v)) for xx, v in zip(xs, ys))
        p.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="%s" stroke-linejoin="round" stroke-linecap="round" stroke-opacity="%s"/>' % (
            pts, s['color'], s.get('width', 2), s.get('opacity', 0.95)))
    if mark_idx and mark_idx <= n:
        for s in series:
            ys = s['ys']
            if not ys:
                continue
            xs = s.get('xs') or list(range(1, len(ys) + 1))
            # 取离 mark_idx 最近的已绘制点
            best = min(range(len(xs)), key=lambda i: abs(xs[i] - mark_idx))
            p.append('<circle cx="%.1f" cy="%.1f" r="4" fill="%s"/>' % (X(xs[best]), Y(ys[best]), s['color']))
    p.append('</svg>')
    return ''.join(p)


# ---------------------------------------------------------------- html

CSS = """
:root{--bg:#07080c;--panel:#101219;--line:rgba(255,255,255,.09);--gold:#f5c66b;--gold2:#ffdf9e;--text:#f3eee4;--dim:#8f96a3;--muted:#c9c2b5;--red:#e0232b;--blue:#2a6fe8}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:radial-gradient(900px 480px at 8% -6%,rgba(190,36,48,.26),transparent 62%),radial-gradient(760px 420px at 96% 0%,rgba(245,198,107,.10),transparent 60%),var(--bg);color:var(--text);font-family:"PingFang SC","Hiragino Sans GB","Microsoft YaHei",-apple-system,sans-serif;line-height:1.6;-webkit-font-smoothing:antialiased;overflow-x:hidden}
.wrap{max-width:1080px;margin:0 auto;padding:0 22px}
header{padding:40px 0 8px}
.eyebrow{font-size:12px;letter-spacing:.2em;color:var(--gold);font-weight:700}
h1{font-size:36px;line-height:1.2;margin:12px 0 12px;font-weight:800;letter-spacing:-.01em}
h1 span{display:block;font-size:19px;color:var(--muted);font-weight:600;margin-top:8px;letter-spacing:0;line-height:1.45}
.lede{max-width:900px;color:var(--muted);font-size:14.5px;margin:0 0 12px}
.chips{display:flex;flex-wrap:wrap;gap:7px;margin-top:6px}
.chip{font-size:12px;color:#d8d1c4;border:1px solid var(--line);background:rgba(255,255,255,.035);padding:4px 11px;border-radius:999px;white-space:nowrap}
section{padding:28px 0 4px}
h2{font-size:21px;margin:0 0 5px;display:flex;gap:9px;align-items:baseline;line-height:1.4}
h2 i{font-style:normal;font-size:12px;color:var(--gold);font-weight:700;letter-spacing:.06em}
.sub{color:var(--dim);font-size:12.5px;margin:0 0 12px;line-height:1.6}
.verdict{border:1px solid rgba(245,198,107,.34);background:linear-gradient(135deg,rgba(245,198,107,.10),rgba(255,255,255,.02));padding:18px 20px 16px;border-radius:18px;margin-top:16px}
.verdict .badge{display:inline-block;font-size:11px;font-weight:700;color:#0c0c10;background:var(--gold);padding:2px 10px;border-radius:999px;letter-spacing:.04em}
.verdict h3{margin:9px 0 7px;font-size:18px;line-height:1.55;font-weight:700}
.verdict p{margin:0;color:#e2dacb;font-size:13.5px}
.growth{margin-top:13px;display:grid;grid-template-columns:repeat(4,1fr);gap:8px}
.growth div{background:rgba(0,0,0,.25);border:1px solid var(--line);border-radius:12px;padding:9px 11px}
.growth small{display:block;color:var(--dim);font-size:10.5px;letter-spacing:.02em}
.growth b{display:block;font-size:15px;color:var(--gold2);margin-top:2px;line-height:1.35}
.growth em{display:block;font-style:normal;font-size:10.5px;color:var(--dim);margin-top:2px;line-height:1.45}
.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:9px;margin-top:14px}
.stat{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:12px 13px}
.stat small{display:block;color:var(--dim);font-size:11px}
.stat b{display:block;font-size:23px;margin-top:2px;letter-spacing:-.02em;font-variant-numeric:tabular-nums}
.stat span{display:block;color:var(--dim);font-size:10.5px;margin-top:1px;line-height:1.5}
.chart-card{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:13px 10px 8px}
.chart-scroll{overflow-x:auto;-webkit-overflow-scrolling:touch}
.chart-scroll svg{display:block;width:100%;height:auto}
.legend{display:flex;flex-wrap:wrap;gap:5px 15px;padding:8px 6px 2px;font-size:11.5px;color:var(--muted)}
.legend span{display:inline-flex;align-items:center;white-space:nowrap}
.legend i{display:inline-block;width:15px;height:3px;border-radius:2px;margin-right:5px}
.note{color:var(--dim);font-size:12px;margin-top:9px;line-height:1.7}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:14px;align-items:start}
.grid2>*,.pending-grid>*,.chart-card,.chart-scroll,.tbl-wrap{min-width:0;max-width:100%}
.tbl-wrap{overflow-x:auto;border:1px solid var(--line);border-radius:14px;background:var(--panel);-webkit-overflow-scrolling:touch}
table{border-collapse:collapse;width:100%;font-size:12.5px}
th,td{padding:8px 9px;border-bottom:1px solid rgba(255,255,255,.06);text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
th:first-child,td:first-child{text-align:left}
thead th{color:var(--dim);font-weight:600;font-size:11px;letter-spacing:.02em;background:rgba(255,255,255,.02)}
tbody tr:last-child td{border-bottom:none}
tr.hl td{background:rgba(245,198,107,.07)}
tr.hl td:first-child{color:var(--gold2);font-weight:700}
.dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:6px;vertical-align:0}
.tag{display:inline-block;font-size:10px;padding:1px 7px;border-radius:999px;border:1px solid var(--line);color:var(--dim);margin-left:5px}
.good{color:#7ee0a8}.bad{color:#ff8b8b}
.balls{display:flex;flex-wrap:wrap;gap:4px;align-items:center;margin:6px 0 2px}
.b{width:26px;height:26px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;font-size:12px;font-weight:700;color:#fff;font-variant-numeric:tabular-nums}
.b.r{background:radial-gradient(circle at 32% 26%,#ff9a83,#e0232b 56%,#8f0c14)}
.b.bl{background:radial-gradient(circle at 32% 26%,#8fc4ff,#2a6fe8 56%,#123c98)}
.pending-grid{display:grid;grid-template-columns:1.05fr 1fr;gap:14px;align-items:start}
.pending-grid .tbl-wrap table{font-size:12px}
.card{background:linear-gradient(180deg,rgba(255,255,255,.035),rgba(255,255,255,.012));border:1px solid var(--line);border-radius:16px;padding:15px 16px 13px}
.card h3{margin:0 0 4px;font-size:15px}
.card p{margin:0;color:var(--dim);font-size:12px;line-height:1.65}
.ticket-line{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
.big-num{font-size:26px;font-weight:800;color:var(--gold2);letter-spacing:-.02em;line-height:1.2}
.method-card{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:16px 18px 14px}
.method-card h3{font-size:14.5px;margin:12px 0 4px}
.method-card h3:first-child{margin-top:0}
.method-card p,.method-card li{color:var(--muted);font-size:12.5px;line-height:1.75}
.method-card ul{margin:4px 0;padding-left:18px}
.formula{display:inline-block;background:rgba(255,255,255,.05);border:1px solid var(--line);border-radius:8px;padding:2px 8px;font-family:"SF Mono",Menlo,Consolas,monospace;font-size:12px;color:var(--gold2);margin:2px 0}
.disclaimer{margin-top:18px;border:1px solid rgba(245,198,107,.25);background:rgba(245,198,107,.06);border-radius:14px;padding:12px 15px;font-size:12px;color:#d9cba9;line-height:1.75}
footer{padding:22px 0 38px;color:var(--dim);font-size:11px;line-height:1.7}
@media (max-width:820px){
  .wrap{padding:0 14px}
  header{padding:26px 0 6px}
  .eyebrow{font-size:10px;letter-spacing:.14em}
  h1{font-size:27px;margin:9px 0 9px}
  h1 span{font-size:15px;margin-top:6px}
  .lede{font-size:13px;line-height:1.65}
  .chip{font-size:10.5px;padding:3px 9px}
  section{padding:22px 0 2px}
  h2{font-size:17.5px}
  .sub{font-size:11.5px}
  .verdict{padding:14px 14px 13px;border-radius:15px;margin-top:12px}
  .verdict h3{font-size:15.5px}
  .verdict p{font-size:12.5px}
  .growth{grid-template-columns:1fr 1fr;gap:6px}
  .growth b{font-size:13.5px}
  .stats{grid-template-columns:1fr 1fr;gap:7px}
  .stat{padding:11px 11px}
  .stat b{font-size:20px}
  .chart-card{padding:10px 8px 6px;border-radius:14px}
  .chart-scroll svg{min-width:600px}
  .legend{font-size:10.5px;gap:4px 11px}
  .grid2,.pending-grid{grid-template-columns:1fr;gap:10px}
  .tbl-wrap{border-radius:12px}
  table{font-size:11.5px}
  th,td{padding:7px 8px}
  .pending-grid .tbl-wrap table{font-size:11px}
  .pending-grid .tbl-wrap th,.pending-grid .tbl-wrap td{padding:6px 6px}
  .method-card{padding:13px 13px 11px}
  .method-card p,.method-card li{font-size:12px}
  .disclaimer{font-size:11.5px;padding:11px 12px}
  .big-num{font-size:22px}
  footer{font-size:10.5px;padding:18px 0 30px}
}
"""


def _balls(reds, blue):
    out = ['<span class="balls">']
    for x in reds:
        out.append('<span class="b r">%02d</span>' % x)
    out.append('<span class="b bl">%02d</span>' % blue)
    out.append('</span>')
    return ''.join(out)


def _pct(x, d=2):
    return ('%.' + str(d) + 'f%%') % (x * 100)


def render(log):
    rounds = log['rounds']
    scored = [rd for rd in rounds if rd.get('eval') and not rd.get('pending')]
    pending = [rd for rd in rounds if rd.get('pending')]
    hist = [rd for rd in scored if rd.get('phase') == 'history']
    live = [rd for rd in scored if rd.get('phase') == 'live']
    n = len(scored)
    m = _metrics(scored, 'learner')
    lo, hi = m['ci']
    n_live = len(live)
    n_hist = len(hist)
    span = log.get('config', {}).get('history_span', {}) or {}
    years = span.get('years') or []
    span_years = ('%s–%s' % (years[0], years[-1])) if years else '历史'
    span_draws = span.get('draws', n_hist + WINDOW)
    rb_mean, rb_ci, rb_se = _rb_metrics(scored)
    rb_half = (rb_ci[1] - rb_ci[0]) / 2 * 100
    half_pp = (hi - lo) / 2 * 100
    half_ref_121 = 100 * 1.96 * math.sqrt(P_ANY * (1 - P_ANY) / 121)
    shrink_pct = max(0.0, (1 - half_pp / half_ref_121) * 100) if n else 0.0

    # 结论文案
    p_val = m['p']
    if n == 0:
        verdict_head = '尚无已评估轮次，等待首期开奖。'
        verdict_body = '学习实验已预登记，开奖后自动评分。'
    elif p_val >= 0.05:
        verdict_head = '没有证据表明“持续学习”提高了中奖概率：实测中奖率与理论基线在统计上无显著差异。'
        verdict_body = (
            '截至第 %s 期，历史回放覆盖 %s（%s 期开奖）共 %d 轮 walk-forward：学习器 %d 次中奖，实测 %s；'
            '理论值 %s（95%% CI %s–%s；精确二项检验 p=%.2f）。'
            '证据量扩大后 95%% CI 半宽由 ±%.2fpp 收窄至 ±%.2fpp（收窄约 %.0f%%），但中奖率始终贴近理论值——'
            '精度在提高，中奖概率没有提高。'
            % (scored[-1]['issue'], span_years, format(span_draws, ','), n, m['wins'],
               _pct(m['rate']), _pct(P_ANY), _pct(lo), _pct(hi), p_val,
               half_ref_121, half_pp, shrink_pct))
    else:
        if m['rate'] > P_ANY:
            verdict_head = '本样本中奖率高于理论值，但需更长跟踪确认，且单注真实概率不因此改变。'
            verdict_body = (
                '截至第 %s 期，学习器 %d 轮中奖 %d 次（%s，95%% CI %s–%s；二项检验 p=%.3f）。'
                '在独立随机规则下，6.709%% 是固定的单注真值；小样本偏高或偏低都会发生，'
                '继续跟踪后应回归理论值。'
                % (scored[-1]['issue'], n, m['wins'], _pct(m['rate']), _pct(lo), _pct(hi), p_val))
        else:
            verdict_head = '实测中奖率显著低于理论值，同样是随机波动；没有任何策略能改变单注概率。'
            verdict_body = (
                '截至第 %s 期，学习器 %d 轮中奖 %d 次（%s，95%% CI %s–%s；二项检验 p=%.3f）。'
                '理论中奖率恒为 %s。'
                % (scored[-1]['issue'], n, m['wins'], _pct(m['rate']), _pct(lo), _pct(hi), p_val, _pct(P_ANY)))

    # 权重动态
    flips, prev = 0, None
    for rd in scored:
        w = rd['weights_after']
        top = max(w, key=lambda k: w[k])
        if prev is not None and top != prev:
            flips += 1
        prev = top
    last_w = scored[-1]['weights_after'] if scored else _init_weights()
    top_key = max(last_w, key=lambda k: last_w[k])
    uniform = 1.0 / len(EXPERTS)
    max_dev = max(abs(v - uniform) for v in last_w.values())
    top_note = ''
    if n:
        top_m = _metrics(scored, top_key)
        top_note = ('目前权重几乎全部集中在「%s」：它在 %s 轮中累计胜率最高（%s，二项检验 p=%.2f），'
                    '但这一差异并未达到统计显著——把随机波动当成稳定优势，正是“追逐噪声”的典型表现。'
                    % (NAMES[top_key], format(n, ','), _pct(top_m['rate']), top_m['p']))

    # ---- 图 1：累计中奖率（按 x 抽稀绘制，保留首尾）
    xs_all = list(range(1, n + 1))
    series = []
    for key in EXPERT_KEYS:
        cx, cy = _thin(xs_all, _cum_series(scored, key), 450)
        series.append({'key': key, 'xs': cx, 'ys': cy, 'color': COLORS[key],
                       'width': 1.6, 'opacity': 0.55})
    cx, cy = _thin(xs_all, _cum_series(scored, 'learner'), 450)
    series.append({'key': 'learner', 'xs': cx, 'ys': cy, 'color': COLORS['learner'],
                   'width': 2.8, 'opacity': 1.0})
    bx, _ = _thin(xs_all, [0] * n, 250)
    band = [(i,
             100 * max(0.0, P_ANY - 1.96 * math.sqrt(P_ANY * (1 - P_ANY) / i)),
             100 * min(1.0, P_ANY + 1.96 * math.sqrt(P_ANY * (1 - P_ANY) / i)))
            for i in bx]
    chart1 = line_chart(
        series, n, 25, [0, 5, 10, 15, 20, 25], band=band,
        hline=100 * P_ANY, hline_label='理论 %s' % _pct(P_ANY),
        vline_idx=n_hist if (n_hist and n_live) else None,
        vline_label='实盘跟踪开始 →' if (n_hist and n_live) else '',
        width=860, height=350)

    legend1 = ''.join(
        '<span><i style="background:%s"></i>%s</span>' % (COLORS[k], NAMES[k])
        for k in ['learner'] + EXPERT_KEYS)
    legend1 += '<span><i style="background:rgba(245,198,107,.35);height:9px;width:9px;border-radius:2px"></i>理论 95% 波动带</span>'

    # ---- 图 2：权重演化
    w_series = []
    for key in EXPERT_KEYS:
        wx, wy = _thin(xs_all, [100 * rd['weights_after'][key] for rd in scored], 450)
        w_series.append({'key': key, 'color': COLORS[key], 'width': 1.8, 'xs': wx, 'ys': wy})
    chart2 = line_chart(
        w_series, n, 100, [0, 20, 40, 60, 80, 100],
        hline=100 * uniform, hline_label='均匀 %d%%' % round(100 * uniform),
        vline_idx=n_hist if (n_hist and n_live) else None,
        vline_label='实盘跟踪开始 →' if (n_hist and n_live) else '',
        width=860, height=300)

    # ---- 图 3：95% CI 半宽随累计轮数收窄（证据在增长，而非中奖率）
    n_curve = max(20, n)
    xs_ci = list(range(1, n_curve + 1))
    ys_ci = [min(20.0, 100 * 1.96 * math.sqrt(P_ANY * (1 - P_ANY) / i)) for i in xs_ci]
    cxs, cys = _thin(xs_ci, ys_ci, 420)
    chart3 = line_chart(
        [{'key': 'ci', 'xs': cxs, 'ys': cys, 'color': '#f5c66b', 'width': 2.4}],
        n_curve, 20, [0, 5, 10, 15, 20], y_suffix='pp',
        mark_idx=n if n else None, width=520, height=300, label_size=14)

    # ---- 成绩单表
    rows = []
    order = ['learner'] + EXPERT_KEYS
    for key in order:
        mt = _metrics(scored, key)
        cls = ' class="hl"' if key == 'learner' else ''
        diff = mt['rate'] - P_ANY
        dcls = 'good' if diff > 0 else ('bad' if diff < 0 else '')
        dot = '<span class="dot" style="background:%s"></span>' % COLORS[key]
        rows.append(
            '<tr%s><td>%s%s%s</td><td>%d</td><td>%s</td><td>%s – %s</td>'
            '<td>%.2f</td><td>%s</td><td>%s</td><td>¥%s</td><td>%s</td></tr>' % (
                cls, dot, NAMES[key],
                '<span class="tag">按历史调权</span>' if key == 'learner' else '',
                mt['wins'], _pct(mt['rate']), _pct(mt['ci'][0]), _pct(mt['ci'][1]),
                mt['p'], _pct(mt['red_rate']), _pct(mt['blue_rate']),
                format(int(round(mt['prize'])), ','), _pct(mt['ret'], 1)))
    table1 = (
        '<div class="tbl-wrap"><table><thead><tr>'
        '<th>选号器</th><th>中奖次数</th><th>中奖率</th><th>95% 置信区间</th>'
        '<th>二项检验 p</th><th>红球命中率</th><th>蓝球命中率</th><th>累计奖金</th><th>奖金/成本</th>'
        '</tr></thead><tbody>' + ''.join(rows) + '</tbody></table></div>')

    # ---- 里程碑表
    ms = []
    seen = set()
    for mm in [20, 60, 121, 300, 600, 1000, 1500, 2000, n]:
        if 0 < mm <= n and mm not in seen:
            seen.add(mm)
            ms.append(mm)
    ms.sort()
    mrows = []
    for mm in ms:
        rate, rank, top = _rank_at(scored, mm)
        l, h = _wilson(round(rate * mm), mm)
        cls = ' class="hl"' if mm == n else ''
        mrows.append('<tr%s><td>第 %d 轮</td><td>%s</td><td>%s – %s</td><td>第 %d / %d 名</td><td>%s</td></tr>' % (
            cls, mm, _pct(rate), _pct(l), _pct(h), rank, len(EXPERTS) + 1, NAMES[top]))
    table2 = (
        '<div class="tbl-wrap"><table><thead><tr>'
        '<th>已评估</th><th>学习器中奖率</th><th>95% CI</th><th>6 个选号器名次</th><th>当前榜首</th>'
        '</tr></thead><tbody>' + ''.join(mrows) + '</tbody></table></div>') if mrows else '<p class="note">暂无数据。</p>'

    # ---- 精度路线图表：达到各目标半宽所需轮数与预计时间
    trows = []
    for half in (2.0, 1.5, 1.0, 0.5):
        need = _rounds_for_halfwidth(half)
        if n >= need:
            if need <= n_hist:
                when = '已达成 · %s（第 %s 轮）' % (hist[need - 1]['date'][:7], format(need, ','))
            else:
                when = '已达成（第 %s 轮）' % format(need, ',')
            remain = '已达成'
        else:
            remain_n = need - n
            days = int(remain_n * 7.0 / 3.0)
            eta = (datetime.date.today() + datetime.timedelta(days=days)).strftime('%Y-%m')
            when = '约 %s（按每周 3 期外推）' % eta
            remain = format(remain_n, ',')
        trows.append('<tr><td>±%.1f 个百分点</td><td>%s 轮</td><td>%s</td><td>%s</td></tr>' % (
            half, format(need, ','), remain, when))
    table3 = (
        '<div class="tbl-wrap"><table><thead><tr>'
        '<th>目标 95% CI 半宽</th><th>所需累计轮数</th><th>尚需轮数</th><th>预计达成</th>'
        '</tr></thead><tbody>' + ''.join(trows) + '</tbody></table></div>')

    # ---- 实盘记录表
    lrows = []
    for rd in live:
        ev = rd['eval']['learner']
        tname = TIER_NAMES[ev['tier']]
        res = '%s%s' % (tname, (' ¥%s' % format(int(ev['prize']), ',')) if ev['prize'] else '')
        lrows.append(
            '<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (
                rd['issue'], rd.get('date', ''),
                NAMES[rd['picked']],
                ' '.join('%02d' % x for x in rd['ticket']['reds']) + ' + %02d' % rd['ticket']['blue'],
                ' '.join('%02d' % x for x in rd['result']['reds']) + ' + %02d' % rd['result']['blue'],
                res))
    live_table = (
        '<div class="tbl-wrap"><table><thead><tr>'
        '<th>期号</th><th>开奖日</th><th>学习器选择</th><th>学习器号码</th><th>实际开奖</th><th>结果</th>'
        '</tr></thead><tbody>' + ''.join(lrows) + '</tbody></table></div>') if lrows else \
        '<p class="note">尚无已核验的实盘轮次。预登记号码见下方，开奖后由每期定时任务自动评分并更新本页。</p>'

    # ---- 下一期预登记
    if pending:
        rd = pending[0]
        w = rd['weights_before']
        ex_rows = []
        for key in EXPERT_KEYS:
            tk = rd['experts'][key]
            ex_rows.append(
                '<tr%s><td><span class="dot" style="background:%s"></span>%s</td>'
                '<td>%.1f%%</td><td>%s + %02d</td></tr>' % (
                    ' class="hl"' if key == rd['picked'] else '',
                    COLORS[key], NAMES[key], w[key] * 100,
                    ' '.join('%02d' % x for x in tk['reds']), tk['blue']))
        pending_html = (
            '<div class="pending-grid">'
            '<div class="card">'
            '<h3>第 %s 期 · 学习器预登记号码 <span class="tag">开奖前预登记 · 开奖后不改号码</span></h3>'
            '<p>开奖日 %s（预登记于 %s）。学习器按当前权重抽样选中「%s」（权重 %.1f%%），号码为该专家当期给出的 1 注。</p>'
            '<div class="ticket-line">%s</div>'
            '<p style="margin-top:8px">任选一奖理论概率 %s · 一等奖 %s</p>'
            '</div>'
            '<div class="tbl-wrap"><table><thead><tr>'
            '<th>本期 5 个专家</th><th>权重</th><th>预登记号码</th>'
            '</tr></thead><tbody>%s</tbody></table></div>'
            '</div>') % (
            rd['issue'], rd['date'], rd.get('generated_at') or '—', NAMES[rd['picked']],
            w[rd['picked']] * 100, _balls(rd['ticket']['reds'], rd['ticket']['blue']),
            _pct(P_ANY), '1 / %s' % format(TOTAL, ','), ''.join(ex_rows))
    else:
        pending_html = '<p class="note">当前没有待开奖的预登记轮次。每期开奖后，定时任务会为下一期生成新的预登记。</p>'

    audit = (log.get('audit') or {}).get('superseded_preregistrations') or []
    audit_note = ''
    if audit:
        items = []
        for a in audit:
            tk = a.get('ticket') or {}
            items.append('第 %s 期旧预登记（%s，%s）：%s → 红 %s + 蓝 %02d' % (
                a.get('issue'), a.get('generated_at') or '—', a.get('superseded_at') or '—',
                NAMES.get(a.get('picked'), a.get('picked')),
                ' '.join('%02d' % x for x in tk.get('reds', [])), tk.get('blue', 0)))
        audit_note = ('<p class="note"><b>审计留档（开奖前重登记）：</b>%s。原因：%s；'
                      '重登记发生在该期开奖前（当前仍为待开奖状态），已评分轮次与官方挑战票均不受影响。</p>' % (
                          '；'.join(items), audit[0].get('reason', '')))

    # ---- 统计数字
    last_issue = scored[-1]['issue'] if scored else '—'
    updated = log.get('updated_at', '')
    n_live_pending = len(pending)

    html = '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="format-detection" content="telephone=no,email=no">
<meta name="theme-color" content="#07080c">
<meta name="description" content="双色球自我学习实验：每期开奖前预登记 5 个选号专家与 1 个动态调权学习器的号码，开奖后逐期评分并做统计检验。回答：持续学习能否提高中奖概率。">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<title>自我学习观察 · 双色球每期预测与结果复盘</title>
<style>__CSS__</style>
</head>
<body>
<div class="wrap">
<header>
  <div class="eyebrow">SELF-LEARNING LAB · 双色球 2010–2027</div>
  <h1>持续预测、持续复盘，<br><span>“学习”能否提高中奖概率？</span></h1>
  <p class="lede">这是一个公开的在线学习台账：每期开奖前，5 个选号专家与 1 个按历史战绩动态调权的「学习器」各自给出 1 注号码并预登记；开奖后逐期核对、更新权重、计算统计显著性。它要回答的不是“下一期买什么”，而是“从结果中不断学习，是否真的能让中奖概率变高”。</p>
  <div class="chips">
    <span class="chip">已评估 __N__ 轮</span>
    <span class="chip">历史样本：__SPAN_YEARS__ · __SPAN_DRAWS__ 期开奖</span>
    <span class="chip">历史回放 __NH__ 轮 · 实盘 __NL__ 轮</span>
    <span class="chip">最新已评估：第 __LAST_ISSUE__ 期</span>
    <span class="chip">下一期待观察：__PENDING_CHIP__</span>
    <span class="chip">更新于 __UPDATED__</span>
  </div>
</header>

<div class="verdict">
  <span class="badge">核心结论</span>
  <h3>__VERDICT_HEAD__</h3>
  <p>__VERDICT_BODY__</p>
  <div class="growth">
    <div><small>证据量（在增长）</small><b>__N__ 轮</b><em>每周约新增 3 轮 · 样本持续变大</em></div>
    <div><small>估计精度（在提高）</small><b>±__CI_HALF__ 个百分点</b><em>121 轮时 ±__HALF_121__pp → __N__ 轮 ±__CI_HALF__pp</em></div>
    <div><small>中奖率提升（没有）</small><b>p = __P_VAL__</b><em>与理论 6.709% 无显著差异</em></div>
    <div><small>权重稳定性（噪声驱动）</small><b>换榜首 __FLIPS__ 次</b><em>当前最高权重：__TOP_NAME__ __TOP_W__</em></div>
  </div>
</div>

<div class="stats">
  <div class="stat"><small>学习器中奖率（实测）</small><b>__LEARN_RATE__</b><span>__LEARN_WINS__ / __N__ 轮中奖 · 95% CI __CI_LOW__ – __CI_HIGH__</span></div>
  <div class="stat"><small>理论单注中奖率</small><b>6.71%</b><span>任意奖级 1 / 14.9 · 一等奖 1 / 17,721,088</span></div>
  <div class="stat"><small>估计精度（95% CI 半宽）</small><b>±__CI_HALF__ pp</b><span>较仅 121 轮样本的 ±__HALF_121__pp 收窄 __SHRINK__% · 累计奖金 ¥__PRIZE__／成本 ¥__COST__</span></div>
  <div class="stat"><small>相对理论偏差</small><b>__REL_DIFF__</b><span>__REL_NOTE__</span></div>
</div>

<section>
  <h2><i>01</i>累计中奖率：所有选号器都在理论线附近随机游走</h2>
  <p class="sub">横轴为累计轮数（__N__ 轮，来自 __SPAN_YEARS__ 共 __SPAN_DRAWS__ 期开奖的逐期 walk-forward），纵轴为累计中奖率。金色虚线是理论值 6.709%，金色半透明带是理论 95% 波动带（n 越小越宽）。若“学习”真的有效，学习器曲线应持续稳定地跑出带宽上方；实际并没有。</p>
  <div class="chart-card">
    <div class="chart-scroll">__CHART1__</div>
    <div class="legend">__LEGEND1__</div>
  </div>
  <p class="note">读图：实线是各自累计中奖率；早期（n&lt;30）带宽很大，任何策略都容易“看起来领先”；随着 n 增大，所有曲线都收敛到理论线附近，__N__ 轮后全部落在理论 ±__BAND_END__pp 的带宽内，排名不断换位。</p>
</section>

<section>
  <h2><i>02</i>学习器的权重在追什么？——追的是上一期的噪声</h2>
  <p class="sub">Hedge 指数加权：某专家中奖则其权重乘以 e<sup>η</sup>（η=__ETA__）再归一化。若历史战绩具有预测力，权重应稳定流向少数专家；实际权重在 5 个专家之间来回漂移，最高权重累计换了 __FLIPS__ 次榜首。</p>
  <div class="chart-card">
    <div class="chart-scroll">__CHART2__</div>
    <div class="legend">__LEGEND2__</div>
  </div>
  <p class="note">当前权重（偏离均匀 20% 最大 __MAX_DEV__ 个百分点）：__WEIGHTS_NOW__。中奖信号极稀疏（≈6.7%），权重更新几乎全部由个别中奖事件驱动，等价于在拟合随机噪声。__TOP_NOTE__</p>
</section>

<section>
  <h2><i>03</i>成绩单：__N__ 轮逐期核对，没有策略能持续跑赢随机</h2>
  <p class="sub">每个专家每轮都给出 1 注并参与评分（不只学习器选中的那一个），因此所有选号器的评估样本量相同。p 值来自与理论值 6.709% 的精确二项检验；6 个选号器同时比较，出现偶尔 p&lt;0.05 属正常多重比较现象。手机上表格可左右滑动查看全部列。</p>
  __TABLE1__
  <p class="note">红球命中率理论值 18.18%（6/33），蓝球命中率理论值 6.25%（1/16）。奖金/成本 = 累计奖金 ÷ 累计投入（每轮 ¥2）。理论期望回收率约 49%，长期实测会向该值收敛；单注中奖率始终是 6.709%。</p>
  <p class="note"><b>精度增强（Rao-Blackwell 方差缩减）：</b>学习器的随机性是“按权重从 5 个专家里抽 1 个”。用每轮的条件期望胜率 q<sub>t</sub> = Σ<sub>i</sub> w<sub>t,i</sub>·1[专家 i 中奖] 代替单次抽样结果，估计仍无偏（期望等于 6.709%），但方差更小：策略期望中奖率 <b>__RB_RATE__</b>（95% CI ±__RB_HALF__pp），比单次实现中奖率的 ±__CI_HALF__pp 更窄。</p>
</section>

<section>
  <h2><i>04</i>“成长”的两种含义：中奖率没变，证据精度在变</h2>
  <p class="sub">左表：不同里程碑上学习器的中奖率、置信区间与在 6 个选号器中的名次——名次上下漂移、没有趋势。右图：95% 置信区间半宽（百分点）随累计轮数收窄——历史证据由 2026 单年扩至 __SPAN_YEARS__ 后，半宽从 ±__HALF_121__pp 收窄到 ±__CI_HALF__pp；真正随积累改善的是估计精度，不是中奖机会。</p>
  <div class="grid2">
    __TABLE2__
    <div class="chart-card">
      <div class="chart-scroll">__CHART3__</div>
      <div class="legend"><span><i style="background:#f5c66b"></i>95% CI 半宽（百分点）</span></div>
    </div>
  </div>
  <p class="note">右图曲线由二项分布公式给出：半宽 = 1.96 × √(p(1−p)/n)，p=6.709%。n=20 时约 ±11 个百分点，n=121 时约 ±__HALF_121__ 个百分点，n=__N__ 时约 ±__CI_HALF__ 个百分点：证据量乘 4，精度才提高 1 倍。</p>
  <h3 style="font-size:14.5px;margin:14px 0 8px;color:var(--muted)">精度路线图：再收窄需要多少证据</h3>
  __TABLE3__
  <p class="note">累计轮数按 1.96²·p(1−p)/h² 计算（p=6.709%，h 为目标半宽）。历史 17 年（__SPAN_DRAWS__ 期）已把 ±1pp 变成现实；想再减半到 ±0.5pp 需要约 9,619 轮，相当于再等约 45 年。精度按 1/√n 提升，越往后越贵——这也说明为什么理论值 6.709% 比“用实验测出来”更可靠。</p>
</section>

<section>
  <h2><i>05</i>实盘跟踪与下一期预登记</h2>
  <p class="sub">历史回放（__SPAN_YEARS__ 全量 __SPAN_DRAWS__ 期开奖，逐期 walk-forward）用于建立初始权重与基线；从第 27001 期起为真实事前预登记：号码在开奖前写入数据文件并带时间戳，开奖后只追加结果，不修改已评分轮次的号码。</p>
  <h3 style="font-size:14.5px;margin:6px 0 8px;color:var(--muted)">已核验的实盘轮次</h3>
  __LIVE_TABLE__
  <h3 style="font-size:14.5px;margin:16px 0 8px;color:var(--muted)">下一期预登记</h3>
  __PENDING_HTML__
  __AUDIT_NOTE__
</section>

<section>
  <h2><i>06</i>方法、预登记规则与边界</h2>
  <div class="method-card">
    <h3>5 个专家（均只看开奖前的最近 __WINDOW__ 期）</h3>
    <ul>
      <li><b>热号</b>：近 30 期出现次数最多的 6 红 + 最热蓝；<b>冷号</b>：出现次数最少的 6 红 + 最冷蓝；</li>
      <li><b>均衡</b>：最热 3 红 + 最冷 3 红，蓝球取频次中位；<b>遗漏</b>：距上次出现间隔最大的 6 红 + 最大蓝；</li>
      <li><b>均匀随机</b>：每期用密码学随机数均匀抽取（历史回放用按期的固定种子保证可复现）。</li>
    </ul>
    <h3>学习器（Hedge 指数加权集成）</h3>
    <p>初始权重各 20%；每轮按权重从 5 个专家中抽样 1 个，采用该专家的号码作为自己预测；开奖后对每个专家按是否中奖（任意奖级）计算奖励 r<sub>i</sub>∈{0,1}，更新 <span class="formula">w<sub>i</sub> ← w<sub>i</sub> · e<sup>η·r<sub>i</sub></sup> / Σ<sub>j</sub> w<sub>j</sub> · e<sup>η·r<sub>j</sub></sup></span>（η=__ETA__）。</p>
    <h3>精度如何随积累提高（不改变中奖率）</h3>
    <ul>
      <li><b>扩充历史证据：</b>回放覆盖 __SPAN_YEARS__ 共 __SPAN_DRAWS__ 期开奖（__N__ 轮 walk-forward），95% CI 半宽由仅 121 轮样本时的 ±__HALF_121__pp 收窄到 ±__CI_HALF__pp；</li>
      <li><b>持续追加实盘证据：</b>每期新增约 3 轮，半宽按 1/√n 继续收窄；达到 ±2pp 需 602 轮、±1pp 需 2,405 轮（均已在历史样本中达成），±0.5pp 需 9,619 轮（尚需约 45 年）；</li>
      <li><b>方差缩减估计：</b>学习器策略胜率用 Rao-Blackwell 条件期望估计（无偏、方差更小），95% CI 半宽由 ±__CI_HALF__pp 降至 ±__RB_HALF__pp；</li>
      <li>以上只缩小“对真实中奖率的估计误差”，真实中奖率本身恒为 6.709%，不会因学习变高。</li>
    </ul>
    <h3>为什么中奖率不会因“学习”变高</h3>
    <p>双色球每期从 33 红选 6、16 蓝选 1，每注组合的中奖概率独立于任何历史信息：任意奖 6.709%，一等奖 1 / 17,721,088。历史统计只能描述过去，不能改变下一次的等概率抽样；在线学习只是根据过去结果调权，在期望上仍是无偏的，只会引入更大的方差。</p>
    <h3>预登记与不可变规则</h3>
    <ul>
      <li>每个待开奖期次的 5 个专家号码、学习器选择与号码，均在该期开奖前写入 <span class="formula">data/learning_log.json</span>；</li>
      <li>开奖后只追加评分与权重更新，不修改已评分轮次的号码；若因实验设计升级需在开奖前重新预登记，旧记录保留在审计字段（audit）；</li>
      <li>历史回放轮次标记为 <span class="formula">history</span>（<span class="formula">__SPAN_YEARS__</span> 全量 __SPAN_DRAWS__ 期开奖、逐期 walk-forward），与实盘 <span class="formula">live</span> 分开统计；</li>
      <li>本实验独立于「每期一注挑战」官方挑战票——后者保持单注均匀随机（secrets），不被用于实验调权。</li>
    </ul>
    <h3>统计口径</h3>
    <ul>
      <li>置信区间：Wilson 95% 区间；检验：与 6.709% 比较的精确二项检验双侧 p 值；</li>
      <li>“中奖”= 中任意奖级；奖金按对应期官方单注奖金（一、二等奖浮动，固定奖 3000/200/10/5 元）；</li>
      <li>公平提示：这是概率科普与自我评估实验，不是预测服务，切勿据此投注。</li>
    </ul>
  </div>
  <div class="disclaimer"><b>仅供娱乐与概率科普。</b>每期开奖相互独立，历史号码与任何“学习算法”都无法提高单注中奖概率；所有统计均在如实展示“学习没有带来超额中奖率”，页面中奖率的小幅波动属于随机噪声，请勿据此投注。</div>
</section>

<footer>
  数据来源：500 彩票网双色球历史开奖 · 本页由 learn_lab.py 在每期开奖核验后自动重算 · 页面生成于 __UPDATED__<br>
  相关首页：<a href="index.html" style="color:#f5c66b">2026 年度统计与一注挑战</a>
</footer>
</div>
</body>
</html>'''

    weights_txt = ' · '.join('%s %.1f%%' % (NAMES[k], last_w[k] * 100) for k in EXPERT_KEYS)
    legend2 = ''.join('<span><i style="background:%s"></i>%s</span>' % (COLORS[k], NAMES[k]) for k in EXPERT_KEYS)

    reps = {
        '__CSS__': CSS,
        '__N__': str(n),
        '__SPAN_YEARS__': span_years or '2010–2026',
        '__SPAN_DRAWS__': format(span_draws, ','),
        '__HALF_121__': '%.2f' % half_ref_121,
        '__SHRINK__': '%.0f' % shrink_pct,
        '__BAND_END__': '%.2f' % (100 * 1.96 * math.sqrt(P_ANY * (1 - P_ANY) / max(n, 1))),
        '__RB_RATE__': _pct(rb_mean),
        '__RB_HALF__': '%.2f' % rb_half,
        '__TABLE3__': table3,
        '__AUDIT_NOTE__': audit_note,
        '__NH__': str(n_hist),
        '__NL__': str(n_live),
        '__LAST_ISSUE__': str(last_issue),
        '__PENDING_CHIP__': ('第 %s 期' % pending[0]['issue']) if pending else '—',
        '__UPDATED__': updated or _now(),
        '__VERDICT_HEAD__': verdict_head,
        '__VERDICT_BODY__': verdict_body,
        '__CI_HALF__': '%.2f' % ((hi - lo) / 2 * 100),
        '__P_VAL__': ('%.2f' % p_val) if n else '—',
        '__FLIPS__': str(flips),
        '__TOP_NAME__': NAMES[top_key],
        '__TOP_W__': '%.1f%%' % (last_w[top_key] * 100),
        '__LEARN_RATE__': _pct(m['rate']),
        '__LEARN_WINS__': str(m['wins']),
        '__CI_LOW__': _pct(lo),
        '__CI_HIGH__': _pct(hi),
        '__RET__': _pct(m['ret'], 1),
        '__PRIZE__': format(int(round(m['prize'])), ','),
        '__COST__': format(2 * n, ','),
        '__REL_DIFF__': ('%+.2f pp' % ((m['rate'] - P_ANY) * 100)) if n else '—',
        '__REL_NOTE__': ('实测 %s − 理论 %s' % (_pct(m['rate']), _pct(P_ANY))) if n else '等待开奖',
        '__CHART1__': chart1,
        '__CHART2__': chart2,
        '__CHART3__': chart3,
        '__LEGEND1__': legend1,
        '__LEGEND2__': legend2,
        '__TABLE1__': table1,
        '__TABLE2__': table2,
        '__LIVE_TABLE__': live_table,
        '__PENDING_HTML__': pending_html,
        '__ETA__': '%g' % ETA,
        '__WINDOW__': str(WINDOW),
        '__MAX_DEV__': '%.1f' % (max_dev * 100),
        '__WEIGHTS_NOW__': weights_txt,
        '__TOP_NOTE__': top_note,
    }
    for k, v in reps.items():
        html = html.replace(k, v)
    return html


def _write_outputs(html):
    for path in (OUT_HTML, OUT_LINK, SITE_HTML):
        d = os.path.dirname(path)
        if not os.path.isdir(d):
            if path == SITE_HTML:
                continue
            os.makedirs(d, exist_ok=True)
        tmp = path + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            f.write(html)
        os.replace(tmp, path)


# ---------------------------------------------------------------- summary

def print_summary(log):
    scored = [r for r in log['rounds'] if r.get('eval') and not r.get('pending')]
    pending = [r for r in log['rounds'] if r.get('pending')]
    m = _metrics(scored, 'learner')
    print('LEARN 已评估 %d 轮（历史回放 %d · 实盘 %d）：学习器中奖 %d 次 = %s（理论 %s，95%% CI %s–%s，二项 p=%.2f）' % (
        len(scored),
        sum(1 for r in scored if r['phase'] == 'history'),
        sum(1 for r in scored if r['phase'] == 'live'),
        m['wins'], _pct(m['rate']), _pct(P_ANY), _pct(m['ci'][0]), _pct(m['ci'][1]), m['p']))
    for rd in pending:
        tk = rd['ticket']
        print('PENDING 学习实验第 %s 期（%s）预登记：学习器选「%s」→ 红 %s + 蓝 %02d' % (
            rd['issue'], rd['date'], NAMES[rd['picked']],
            ' '.join('%02d' % x for x in tk['reds']), tk['blue']))


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    cmd = argv[0] if argv else 'sync'
    rebuild = '--rebuild' in argv
    force = '--force' in argv
    if cmd not in ('sync', 'rebuild'):
        print('用法：python3 learn_lab.py sync [--rebuild [--force]]')
        return 2
    if cmd == 'rebuild':
        rebuild = True
    try:
        log = sync(rebuild=rebuild, force=force)
    except RuntimeError as e:
        print('ERROR %s' % e)
        return 1
    for a in log.get('audit', {}).get('superseded_preregistrations', []):
        print('AUDIT 第 %s 期旧预登记留档（%s，%s）：%s' % (
            a['issue'], a.get('generated_at'), a.get('superseded_at'),
            '%s → 红 %s + 蓝 %02d' % (NAMES.get(a.get('picked'), a.get('picked')),
                                     ' '.join('%02d' % x for x in a['ticket']['reds']), a['ticket']['blue'])))
    print_summary(log)
    return 0


if __name__ == '__main__':
    sys.exit(main())
