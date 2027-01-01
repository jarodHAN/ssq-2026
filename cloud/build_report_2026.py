#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成《双色球 2026 年度数据盘点 & 每期一注挑战》单文件 HTML。

数据来源：
  data/raw_2026.json          2026 年全部开奖记录（含销量、一/二等奖注数与单注奖金）
  data/challenge_ledger.json  每期挑战票账本（开奖前用密码学随机生成，含已核验结果）
旧版兼容：data/challenge_26149.json + data/result_26149.json（账本缺失时用于回退）
"""
import json, math, os, collections, datetime, html

BASE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(BASE, 'data', 'raw_2026.json')
LEDGER = os.path.join(BASE, 'data', 'challenge_ledger.json')
LEGACY_TICKET = os.path.join(BASE, 'data', 'challenge_26149.json')
LEGACY_RESULT = os.path.join(BASE, 'data', 'result_26149.json')
OUT = os.path.join(BASE, '2026年度统计与一注挑战.html')

WDAY_CN = '一二三四五六日'
TOTAL_COMBOS = math.comb(33, 6) * 16  # 17,721,088
C = math.comb

TIER_DEFS = [
    # key, name, condition, combos
    (1, '一等奖', '6 红 + 1 蓝', C(6, 6) * C(27, 0) * 1),
    (2, '二等奖', '6 红 + 0 蓝', C(6, 6) * C(27, 0) * 15),
    (3, '三等奖', '5 红 + 1 蓝', C(6, 5) * C(27, 1) * 1),
    (4, '四等奖', '5 红 + 0 蓝 或 4 红 + 1 蓝', C(6, 5) * C(27, 1) * 15 + C(6, 4) * C(27, 2) * 1),
    (5, '五等奖', '4 红 + 0 蓝 或 3 红 + 1 蓝', C(6, 4) * C(27, 2) * 15 + C(6, 3) * C(27, 3) * 1),
    (6, '六等奖', '2 红 + 1 蓝 / 1 红 + 1 蓝 / 0 红 + 1 蓝',
     (C(6, 2) * C(27, 4) + C(6, 1) * C(27, 5) + C(27, 6)) * 1),
]
FIXED = {3: 3000, 4: 200, 5: 10, 6: 5}


def tier_of(my_reds, my_blue, w_reds, w_blue):
    hit = len(set(my_reds) & set(w_reds))
    blue = (my_blue == w_blue)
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


def fmt_int(n):
    return '{:,}'.format(int(round(n)))


def fmt_money(n, dec=0):
    return '¥' + ('{:,.%df}' % dec).format(n)


def wday_cn(date_iso):
    return '周' + WDAY_CN[datetime.date.fromisoformat(str(date_iso)[:10]).weekday()]


def load_ledger():
    if os.path.exists(LEDGER):
        try:
            led = json.load(open(LEDGER, encoding='utf-8'))
            entries = sorted(led.get('entries', []), key=lambda e: int(e['issue']))
            if entries:
                return entries
        except Exception:
            pass
    entries = []
    if os.path.exists(LEGACY_TICKET) and os.path.exists(LEGACY_RESULT):
        tk = json.load(open(LEGACY_TICKET, encoding='utf-8'))
        rs = json.load(open(LEGACY_RESULT, encoding='utf-8'))
        entries.append({
            'issue': tk['target_issue'],
            'date': rs.get('date') or tk.get('target_date', ''),
            'reds': sorted(tk['reds']), 'blue': tk['blue'],
            'generated_at': tk.get('generated_at', ''), 'method': tk.get('method', ''),
            'result': {
                'reds': rs['reds'], 'blue': rs['blue'],
                'hit_reds': len(set(tk['reds']) & set(rs['reds'])),
                'hit_blue': tk['blue'] == rs['blue'],
                'tier': rs.get('tier', 0), 'tier_name': rs.get('tier_name', ''),
                'prize': rs.get('prize', 0), 'checked_at': rs.get('checked_at', ''),
            },
        })
    return entries


def load():
    recs = json.load(open(RAW, encoding='utf-8'))
    recs = [r for r in recs if str(r.get('date', '')).startswith('2026')]
    recs.sort(key=lambda r: int(r['issue']))
    entries = load_ledger()
    return recs, entries


def compute(recs, entries):
    n = len(recs)
    s = {}
    s['n'] = n
    s['first_issue'] = recs[0]['issue']
    s['last_issue'] = recs[-1]['issue']
    s['first_date'] = recs[0]['date']
    s['last_date'] = recs[-1]['date']
    sales = [r['sales'] for r in recs if r.get('sales') is not None]
    s['sales_total'] = sum(sales)
    s['sales_avg'] = s['sales_total'] / len(sales) if sales else 0
    s['bets_total'] = s['sales_total'] / 2

    fc = sum(r['first_prize_count'] or 0 for r in recs)
    sc = sum(r['second_prize_count'] or 0 for r in recs)
    fp = sum((r['first_prize_count'] or 0) * (r['first_prize_amount'] or 0) for r in recs)
    sp = sum((r['second_prize_count'] or 0) * (r['second_prize_amount'] or 0) for r in recs)
    s['fc_total'] = fc
    s['sc_total'] = sc
    s['fc_avg_count'] = fc / n
    s['sc_avg_count'] = sc / n
    s['fc_avg_amount'] = fp / fc if fc else 0            # 按中奖注数加权
    s['sc_avg_amount'] = sp / sc if sc else 0
    s['fc_avg_per_draw'] = sum((r['first_prize_amount'] or 0) for r in recs) / n  # 按每期简单平均
    max_first = max(recs, key=lambda r: r['first_prize_amount'] or 0)
    s['fc_max_amount'] = max_first['first_prize_amount'] or 0
    s['fc_max_issue'] = max_first['issue']
    min_first = min((r for r in recs if (r['first_prize_count'] or 0) > 0),
                    key=lambda r: r['first_prize_amount'] or 10 ** 12)
    s['fc_min_amount'] = min_first['first_prize_amount']
    s['fc_min_issue'] = min_first['issue']
    s['sc_max_amount'] = max(r['second_prize_amount'] or 0 for r in recs)
    s['fc_zero_draws'] = [r['issue'] for r in recs if (r['first_prize_count'] or 0) == 0]
    s['pool_latest'] = recs[-1].get('prize_pool') or 0

    # 概率表
    tiers = []
    probs = {}
    for key, name, cond, combos in TIER_DEFS:
        p = combos / TOTAL_COMBOS
        probs[key] = p
        if key == 1:
            amount, kind = s['fc_avg_amount'], '浮动奖 · 2026 加权均值'
        elif key == 2:
            amount, kind = s['sc_avg_amount'], '浮动奖 · 2026 加权均值'
        else:
            amount, kind = FIXED[key], '固定奖'
        tiers.append({
            'key': key, 'name': name, 'cond': cond, 'combos': combos, 'p': p,
            'inv': 1 / p, 'pct': p * 100, 'amount': amount, 'amount_kind': kind,
            'ev': p * amount,
        })
    s['tiers'] = tiers
    s['p_any'] = sum(probs.values())
    s['ev_per_bet'] = sum(t['ev'] for t in tiers)
    s['rtp'] = s['ev_per_bet'] / 2
    s['combos_any'] = sum(t['combos'] for t in tiers)

    # 概率校准：理论中奖注数 vs 实际
    exp_first = s['bets_total'] / TOTAL_COMBOS
    exp_second = s['bets_total'] * 15 / TOTAL_COMBOS
    s['exp_first'] = exp_first
    s['exp_second'] = exp_second
    s['first_ratio'] = fc / exp_first if exp_first else 0
    s['second_ratio'] = sc / exp_second

    # 号码频次
    rc = collections.Counter()
    bc = collections.Counter()
    for r in recs:
        rc.update(r['reds'])
        bc.update([r['blue']])
    s['red_freq'] = {i: rc.get(i, 0) for i in range(1, 34)}
    s['blue_freq'] = {i: bc.get(i, 0) for i in range(1, 17)}
    s['red_exp'] = n * 6 / 33
    s['blue_exp'] = n / 16

    # 回测：原始挑战票（第 1 张，26149）代入 2026 年（其目标期之前）全部开奖
    orig = entries[0]
    orig_issue = int(orig['issue'])
    bt = []
    cost = 0
    won = 0
    for r in recs:
        if int(r['issue']) >= orig_issue:
            continue
        cost += 2
        t = tier_of(orig['reds'], orig['blue'], r['reds'], r['blue'])
        if t:
            if t == 1:
                p = r['first_prize_amount'] or 0
            elif t == 2:
                p = r['second_prize_amount'] or 0
            else:
                p = FIXED[t]
            won += p
            bt.append({'issue': r['issue'], 'date': r['date'], 'reds': r['reds'],
                       'blue': r['blue'], 'tier': t, 'prize': p})
    s['orig'] = orig
    s['bt'] = bt
    s['bt_cost'] = cost
    s['bt_won'] = won
    s['bt_draws'] = cost // 2
    s['bt_roi'] = won / cost if cost else 0
    s['bt_best'] = min((b['tier'] for b in bt), default=0)
    s['bt_exp_hits'] = (cost // 2) * s['p_any']
    s['bt_exp_won'] = (cost // 2) * s['ev_per_bet']

    # 当前挑战（账本最新一期）与每期流水统计
    cur = entries[-1]
    s['cur'] = cur
    s['real'] = cur.get('result')
    done = [e for e in entries if e.get('result')]
    s['lg_entries'] = list(reversed(entries))
    s['lg_n'] = len(entries)
    s['lg_done'] = len(done)
    s['lg_cost'] = 2 * len(done)
    s['lg_won'] = sum((e['result'].get('prize') or 0) for e in done)
    s['lg_hits'] = sum(1 for e in done if (e['result'].get('tier') or 0) > 0)
    s['lg_best'] = min((e['result']['tier'] for e in done if e['result'].get('tier')), default=0)
    s['lg_exp_hits'] = len(done) * s['p_any']
    s['lg_exp_won'] = len(done) * s['ev_per_bet']
    s['lg_roi'] = s['lg_won'] / s['lg_cost'] if s['lg_cost'] else 0
    return s


def ball_html(n, color, sm=False):
    cls = 'ball ' + color + (' sm' if sm else '')
    return '<span class="%s">%02d</span>' % (cls, n)


def balls_html(reds, blue, sm=False):
    out = ''.join(ball_html(r, 'red', sm) for r in sorted(reds))
    out += '<span class="ball-sep"></span>' + ball_html(blue, 'blue', sm)
    return out


def build_fragments(recs, entries, s):
    f = {}
    # ---- stat cards ----
    f['stat_cards'] = f'''
      <div class="stat">
        <div class="stat-label">开奖期数</div>
        <div class="stat-value">{s['n']}<span>期</span></div>
        <div class="stat-sub">第 {s['first_issue']} – {s['last_issue']} 期 · {s['first_date'][5:]} 至 {s['last_date'][5:]}</div>
      </div>
      <div class="stat">
        <div class="stat-label">全年销量</div>
        <div class="stat-value">¥{s['sales_total']/1e8:,.2f}<span>亿</span></div>
        <div class="stat-sub">场均 ¥{s['sales_avg']/1e8:.2f} 亿 · 折合 {s['bets_total']/1e8:,.1f} 亿注</div>
      </div>
      <div class="stat">
        <div class="stat-label">一等奖中出</div>
        <div class="stat-value">{fmt_int(s['fc_total'])}<span>注</span></div>
        <div class="stat-sub">场均 {s['fc_avg_count']:.2f} 注 · 单注加权均值 ¥{s['fc_avg_amount']/1e4:,.1f} 万</div>
      </div>
      <div class="stat">
        <div class="stat-label">二等奖中出</div>
        <div class="stat-value">{fmt_int(s['sc_total'])}<span>注</span></div>
        <div class="stat-sub">场均 {s['sc_avg_count']:.1f} 注 · 单注加权均值 ¥{s['sc_avg_amount']/1e4:,.2f} 万</div>
      </div>
      <div class="stat">
        <div class="stat-label">单注最高头奖</div>
        <div class="stat-value">¥{s['fc_max_amount']/1e4:,.0f}<span>万</span></div>
        <div class="stat-sub">第 {s['fc_max_issue']} 期 · 头奖空开 {len(s['fc_zero_draws'])} 期</div>
      </div>
      <div class="stat">
        <div class="stat-label">奖池滚存</div>
        <div class="stat-value">¥{s['pool_latest']/1e8:,.2f}<span>亿</span></div>
        <div class="stat-sub">截至第 {s['last_issue']} 期</div>
      </div>'''

    # ---- tiers table ----
    rows = []
    maxlog = math.log10(TOTAL_COMBOS)
    for t in s['tiers']:
        w = max(2.0, math.log10(t['inv']) / maxlog * 100)
        if t['key'] <= 2:
            amt = '¥%s' % fmt_int(t['amount'])
            sub = t['amount_kind']
        else:
            amt = '¥%s' % fmt_int(t['amount'])
            sub = '固定奖'
        rows.append(f'''
        <tr>
          <td class="tier-name-cell"><span class="tier-badge t{t['key']}">{t['name']}</span></td>
          <td class="cond">{t['cond']}</td>
          <td class="num combos" data-label="中奖组合数">{fmt_int(t['combos'])}</td>
          <td class="prob-cell" data-label="单注中奖概率">
            <div class="prob-main">1 / {fmt_int(t['inv'])}</div>
            <div class="prob-sub">{(('%.7f' if t['pct'] < 0.001 else '%.6f') % t['pct'])}%</div>
            <div class="pbar"><i style="width:{w:.1f}%"></i></div>
          </td>
          <td class="num amt" data-label="2026 单注奖金">{amt}<small>{sub}</small></td>
          <td class="num ev" data-label="期望贡献 / 注">¥{t['ev']:.4f}</td>
        </tr>''')
    f['tier_rows'] = ''.join(rows)

    # ---- calibration ----
    f['calib'] = f'''
      <div class="calib-row">
        <div class="calib-name">一等奖</div>
        <div class="calib-num"><span>理论应中</span><b>{s['exp_first']:,.1f}</b><em>注</em></div>
        <div class="calib-num"><span>实际中出</span><b>{fmt_int(s['fc_total'])}</b><em>注</em></div>
        <div class="calib-bar"><i style="width:{min(100, s['first_ratio']*100):.1f}%"></i></div>
        <div class="calib-ratio">{s['first_ratio']*100:.1f}%</div>
      </div>
      <div class="calib-row">
        <div class="calib-name">二等奖</div>
        <div class="calib-num"><span>理论应中</span><b>{s['exp_second']:,.1f}</b><em>注</em></div>
        <div class="calib-num"><span>实际中出</span><b>{fmt_int(s['sc_total'])}</b><em>注</em></div>
        <div class="calib-bar"><i class="blue" style="width:{min(100, s['second_ratio']*100):.1f}%"></i></div>
        <div class="calib-ratio">{s['second_ratio']*100:.1f}%</div>
      </div>'''

    # ---- heatmaps ----
    def heat_cells(freq, lo, hi, base_rgb, n):
        cells = []
        for i in range(1, n + 1):
            v = freq[i]
            a = 0.10 + 0.68 * (v - lo) / (hi - lo) if hi > lo else 0.3
            cells.append(f'<div class="hcell" style="background:rgba({base_rgb},{a:.2f})"><b>{i:02d}</b><span>{v} 次</span></div>')
        return ''.join(cells)

    red_lo, red_hi = min(s['red_freq'].values()), max(s['red_freq'].values())
    blue_lo, blue_hi = min(s['blue_freq'].values()), max(s['blue_freq'].values())
    f['red_heat'] = heat_cells(s['red_freq'], red_lo, red_hi, '226,58,63', 33)
    f['blue_heat'] = heat_cells(s['blue_freq'], blue_lo, blue_hi, '52,124,255', 16)

    red_sorted = sorted(s['red_freq'].items(), key=lambda kv: (-kv[1], kv[0]))
    blue_sorted = sorted(s['blue_freq'].items(), key=lambda kv: (-kv[1], kv[0]))
    f['red_top'] = ' '.join(f'<span class="mini-tag">{k:02d}<em>{v}</em></span>' for k, v in red_sorted[:6])
    f['red_bottom'] = ' '.join(f'<span class="mini-tag cold">{k:02d}<em>{v}</em></span>' for k, v in red_sorted[-5:][::-1])
    f['blue_top'] = ' '.join(f'<span class="mini-tag blue-t">{k:02d}<em>{v}</em></span>' for k, v in blue_sorted[:4])
    f['blue_bottom'] = ' '.join(f'<span class="mini-tag blue-c">{k:02d}<em>{v}</em></span>' for k, v in blue_sorted[-4:][::-1])

    # ---- draw table ----
    trows = []
    for r in reversed(recs):
        fc = r['first_prize_count'] or 0
        fa = r['first_prize_amount'] or 0
        sc = r['second_prize_count'] or 0
        sa = r['second_prize_amount'] or 0
        first_cell = ('<span class="void">空开</span>' if fc == 0
                      else f'{fc} 注<small>¥{fa/1e4:,.1f} 万</small>')
        trows.append(f'''
        <tr>
          <td class="num issue">{r['issue']}</td>
          <td class="date">{r['date']}</td>
          <td class="balls-cell"><div class="mini-balls">{balls_html(r['reds'], r['blue'], True)}</div></td>
          <td class="prize-col prize-1" data-label="一等奖">{first_cell}</td>
          <td class="prize-col prize-2" data-label="二等奖">{sc} 注<small>¥{sa/1e4:,.2f} 万</small></td>
        </tr>''')
    f['draw_rows'] = ''.join(trows)

    # ---- backtest ----
    chips = ''.join(
        f'<span class="hit-chip t{b["tier"]}"><b>{b["issue"]}</b> {b["date"][5:]} · {["","一","二","三","四","五","六"][b["tier"]]}等奖 ¥{fmt_int(b["prize"])}</span>'
        for b in sorted(s['bt'], key=lambda b: b['issue']))
    f['bt_chips'] = chips
    f['bt_best_name'] = ('%s等奖' % '一二三四五六'[s['bt_best'] - 1]) if s['bt_best'] else '未中奖'

    # ---- ticket & real（当前期 = 账本最新一期）----
    cur = s['cur']
    f['ticket_balls'] = balls_html(cur['reds'], cur['blue'])
    if s['real']:
        rr = s['real']
        t = rr.get('tier') or 0
        if t:
            verdict = f'<div class="real-verdict win"><b>中得 {["","一","二","三","四","五","六"][t]}等奖</b><span>{fmt_money(rr.get("prize") or 0)}</span></div>'
        else:
            verdict = '<div class="real-verdict lose"><b>未中奖</b><span>与 6 个奖级均未命中</span></div>'
        f['real_block'] = f'''
        <div class="real-strip done">
          <div class="real-head"><span class="dot ok"></span>真实开奖核验 · 第 {cur['issue']} 期（{rr.get('date', cur['date'])} {wday_cn(cur['date'])}）已开奖</div>
          <div class="real-body">
            <div class="real-label">开奖号码</div>
            <div class="balls sm-wrap">{balls_html(rr['reds'], rr['blue'], True)}</div>
            {verdict}
          </div>
        </div>'''
    else:
        f['real_block'] = f'''
        <div class="real-strip pending">
          <div class="real-head"><span class="dot"></span>真实开奖核验 · 第 {cur['issue']} 期（{cur['date']} {wday_cn(cur['date'])}）尚未开奖</div>
          <div class="real-body">
            <div class="real-label">距开奖</div>
            <div class="countdown" id="countdown">计算中…</div>
            <div class="real-note">开奖后自动运行 <code>challenge_period.py cycle</code> 核验并刷新本页，届时显示真实开奖号码与中奖结论。</div>
          </div>
        </div>'''

    # ---- 每期挑战流水账 ----
    lrows = []
    for e in s['lg_entries']:
        r = e.get('result')
        if r:
            hit_r = r.get('hit_reds')
            if hit_r is None:
                hit_r = len(set(e['reds']) & set(r['reds']))
            hit_b = r.get('hit_blue')
            if hit_b is None:
                hit_b = (e['blue'] == r['blue'])
            hit_txt = f'红 {hit_r} · 蓝 {"中" if hit_b else "未中"}'
            draw_cell = f'<div class="mini-balls">{balls_html(r["reds"], r["blue"], True)}</div>'
            t = r.get('tier') or 0
            if t:
                tname = r.get('tier_name') or ('%s等奖' % '一二三四五六'[t - 1])
                res_cell = f'<span class="tier-badge t{t}">{tname}</span>'
                prize_cell = fmt_money(r.get('prize') or 0)
            else:
                res_cell = '<span class="tier-badge t0">未中奖</span>'
                prize_cell = '<span class="void">—</span>'
            row_cls = ' class="win"' if t else ''
        else:
            hit_txt = '<span class="void">待开奖</span>'
            draw_cell = '<span class="void">待官方公布</span>'
            res_cell = '<span class="tier-badge t0">待核验</span>'
            prize_cell = '<span class="void">—</span>'
            row_cls = ''
        lrows.append(f'''
        <tr{row_cls}>
          <td class="issue">{e['issue']}</td>
          <td class="date">{e['date']} {wday_cn(e['date'])}</td>
          <td class="ticket-balls-cell" data-label="挑战票（红 6 + 蓝 1）"><div class="mini-balls">{balls_html(e['reds'], e['blue'], True)}</div></td>
          <td class="draw-balls-cell" data-label="开奖号码">{draw_cell}</td>
          <td class="hits" data-label="命中">{hit_txt}</td>
          <td class="result-cell" data-label="结果">{res_cell}</td>
          <td class="prize-col" data-label="奖金">{prize_cell}</td>
        </tr>''')
    f['ledger_rows'] = ''.join(lrows)
    lg_best_name = ('%s等奖' % '一二三四五六'[s['lg_best'] - 1]) if s['lg_best'] else '未中奖'
    f['ledger_stats'] = f'''
      <div class="bt-card">
        <div class="bt-top">
          <div class="bt-num"><small>已开奖 / 已核验</small><b>{s['lg_done']} 期</b><em>账本共 {s['lg_n']} 期（含待开奖）</em></div>
          <div class="bt-num"><small>累计投入</small><b>¥{fmt_int(s['lg_cost'])}</b><em>每期 1 注 ¥2</em></div>
          <div class="bt-num"><small>中奖次数</small><b class="gold">{s['lg_hits']} 次</b><em>理论期望 {s['lg_exp_hits']:.1f} 次</em></div>
          <div class="bt-num"><small>累计奖金</small><b class="green">¥{fmt_int(s['lg_won'])}</b><em>理论期望 ¥{fmt_int(s['lg_exp_won'])}</em></div>
          <div class="bt-num"><small>最高奖级</small><b>{lg_best_name}</b><em>回报率 {s['lg_roi'] * 100:.1f}%</em></div>
        </div>
      </div>'''
    f['ledger_head'] = '第 %s 期' % cur['issue']

    # ---- JS data ----
    js = {
        'ticket': {'issue': cur['issue'], 'date': cur['date'], 'reds': cur['reds'], 'blue': cur['blue']},
        'floatAvg': {'first': s['fc_avg_amount'], 'second': s['sc_avg_amount']},
        'pAny': s['p_any'],
        'probs': {str(t['key']): t['p'] for t in s['tiers']},
        'backtest': {'draws': s['bt_draws'], 'cost': s['bt_cost'], 'won': s['bt_won'],
                     'hits': len(s['bt']), 'roi': s['bt_roi']},
    }
    f['js_data'] = json.dumps(js, ensure_ascii=False)
    f['generated_at'] = datetime.datetime.now().strftime('%Y-%m-%d %H:%M')
    return f


CSS = r'''
:root{
  --bg:#07080c; --panel:rgba(255,255,255,.035); --panel2:rgba(255,255,255,.06);
  --line:rgba(255,255,255,.09); --line2:rgba(255,255,255,.055);
  --text:#f3eee4; --muted:#9aa1ae; --dim:#6f7684;
  --gold:#f5c66b; --gold2:#ffdf9e; --red:#e23a3f; --red2:#ff7062; --blue:#3f8cff;
  --green:#4ecb8f;
}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{
  margin:0; color:var(--text); background:var(--bg);
  font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Hiragino Sans GB","Microsoft YaHei","Segoe UI",sans-serif;
  line-height:1.65; -webkit-font-smoothing:antialiased; font-variant-numeric:tabular-nums;
}
body::before{
  content:""; position:fixed; inset:0; z-index:-1; pointer-events:none;
  background:
    radial-gradient(1100px 620px at 12% -8%, rgba(190,36,48,.30), transparent 62%),
    radial-gradient(900px 520px at 92% -4%, rgba(245,198,107,.11), transparent 58%),
    radial-gradient(800px 600px at 50% 110%, rgba(63,140,255,.07), transparent 60%);
}
.wrap{max-width:1160px; margin:0 auto; padding:0 24px}
a{color:var(--gold); text-decoration:none}
code{font-family:"SF Mono",Menlo,Consolas,monospace; font-size:.88em; background:rgba(255,255,255,.07); padding:2px 6px; border-radius:5px; color:#e9d9b6}

/* ---------- header ---------- */
.top{padding:54px 0 26px}
.eyebrow{font-size:12px; letter-spacing:.22em; color:var(--gold); font-weight:600; text-transform:uppercase}
h1{font-size:clamp(30px,4.4vw,48px); line-height:1.18; margin:14px 0 14px; font-weight:800; letter-spacing:-.01em}
h1 .gold{background:linear-gradient(120deg,#ffe3a8,#f5c66b 55%,#e7a844); -webkit-background-clip:text; background-clip:text; color:transparent}
.lede{max-width:820px; color:#c9c2b5; font-size:15.5px; margin:0 0 18px}
.chips{display:flex; flex-wrap:wrap; gap:8px}
.chip{font-size:12.5px; color:#cfc7b8; padding:6px 12px; border:1px solid var(--line); border-radius:999px; background:rgba(255,255,255,.03)}
.chip b{color:var(--gold2); font-weight:600}
.notice{margin-top:16px; font-size:12.5px; color:#d6b9a6; background:rgba(226,58,63,.10); border:1px solid rgba(226,58,63,.28); border-radius:10px; padding:9px 14px; display:inline-block}

/* ---------- glass card ---------- */
.card{background:var(--panel); border:1px solid var(--line); border-radius:20px; backdrop-filter:blur(6px)}

/* ---------- hero challenge ---------- */
.hero{margin-top:8px; display:grid; grid-template-columns:1.02fr .98fr; overflow:hidden; position:relative;
  background:linear-gradient(135deg, rgba(170,28,40,.34), rgba(255,255,255,.03) 52%, rgba(245,198,107,.07));
  border:1px solid rgba(245,198,107,.22); box-shadow:0 24px 70px -30px rgba(226,58,63,.5)}
.hero-left{padding:26px 28px 24px; border-right:1px dashed rgba(255,255,255,.14); position:relative}
.hero-right{padding:26px 28px 24px}
.hero-kicker{display:flex; align-items:center; gap:10px; font-size:12px; letter-spacing:.14em; color:var(--gold); font-weight:600}
.hero-kicker i{width:6px; height:6px; border-radius:50%; background:var(--green); box-shadow:0 0 0 4px rgba(78,203,143,.15); display:inline-block}
.hero-title{font-size:19px; font-weight:700; margin:10px 0 4px}
.hero-sub{font-size:13px; color:var(--muted); margin-bottom:20px}
.balls{display:flex; align-items:center; gap:9px; flex-wrap:wrap}
.ball{width:46px; height:46px; border-radius:50%; display:inline-flex; align-items:center; justify-content:center;
  font-weight:800; font-size:18px; color:#fff; flex:none; position:relative; letter-spacing:.02em;
  text-shadow:0 1px 2px rgba(0,0,0,.35)}
.ball.red{background:radial-gradient(circle at 32% 26%, #ff9a83, #e0232b 56%, #8f0c14); box-shadow:inset 0 -4px 8px rgba(0,0,0,.32), inset 0 2px 4px rgba(255,255,255,.28), 0 8px 18px -6px rgba(226,58,63,.55)}
.ball.blue{background:radial-gradient(circle at 32% 26%, #8fc4ff, #2a6fe8 56%, #123c98); box-shadow:inset 0 -4px 8px rgba(0,0,0,.32), inset 0 2px 4px rgba(255,255,255,.28), 0 8px 18px -6px rgba(63,140,255,.55)}
.ball.sm{width:27px; height:27px; font-size:11.5px; box-shadow:inset 0 -2px 4px rgba(0,0,0,.3), inset 0 1px 2px rgba(255,255,255,.25)}
.ball-sep{width:1px; height:28px; background:rgba(255,255,255,.22); margin:0 4px}
.ticket-meta{display:flex; flex-wrap:wrap; gap:8px; margin-top:20px}
.ticket-meta span{font-size:12px; color:#cfc7b8; background:rgba(255,255,255,.05); border:1px solid var(--line2); padding:4px 10px; border-radius:8px}
.odds-row{display:grid; grid-template-columns:repeat(3,1fr); gap:10px; margin-top:18px}
.odds{background:rgba(0,0,0,.22); border:1px solid var(--line2); border-radius:12px; padding:10px 12px}
.odds small{display:block; font-size:11px; color:var(--dim); letter-spacing:.04em}
.odds b{display:block; font-size:15px; color:var(--gold2); margin-top:2px; font-weight:700}
.odds em{display:block; font-style:normal; font-size:11px; color:var(--muted)}

.game-head{display:flex; align-items:center; justify-content:space-between; gap:10px; margin-bottom:14px}
.game-head h2{font-size:15px; margin:0; font-weight:700; letter-spacing:.02em}
.game-head span{font-size:11.5px; color:var(--dim)}
.btns{display:flex; flex-wrap:wrap; gap:9px}
.btn{cursor:pointer; border:1px solid var(--line); background:rgba(255,255,255,.05); color:var(--text);
  font-family:inherit; font-size:13.5px; font-weight:600; padding:10px 16px; border-radius:11px; transition:.16s ease}
.btn:hover{background:rgba(255,255,255,.10); transform:translateY(-1px)}
.btn:disabled{opacity:.5; cursor:default; transform:none}
.btn.primary{background:linear-gradient(120deg,#ffe0a0,#f0b755); color:#2a1a05; border-color:transparent; box-shadow:0 10px 24px -10px rgba(245,198,107,.65)}
.btn.primary:hover{filter:brightness(1.05)}
.sim-out{margin-top:14px; min-height:168px; border:1px dashed rgba(255,255,255,.14); border-radius:14px; padding:14px 16px; background:rgba(0,0,0,.18); display:flex; flex-direction:column; justify-content:center; gap:10px}
.sim-hint{font-size:13px; color:var(--muted)}
.sim-tag{font-size:11.5px; letter-spacing:.08em; color:var(--dim)}
.sim-note{font-size:11.5px; color:var(--dim)}
.verdict{display:flex; align-items:baseline; gap:12px; font-size:15px; padding-top:2px}
.verdict.win b{color:var(--gold2)}
.verdict.win span{color:var(--gold); font-weight:700}
.verdict.lose b{color:#c8c0b3}
.verdict.lose span{color:var(--dim); font-size:12.5px}
@keyframes pop{0%{transform:scale(.3) translateY(8px); opacity:0} 70%{transform:scale(1.12)} 100%{transform:scale(1); opacity:1}}
.ball.pop{animation:pop .38s cubic-bezier(.2,.8,.3,1.2) both}
@keyframes fadeUp{from{opacity:0; transform:translateY(6px)} to{opacity:1; transform:none}}
.fade-up{animation:fadeUp .35s ease both}
.sim-table{width:100%; border-collapse:collapse; font-size:12.5px}
.sim-table th{text-align:left; color:var(--dim); font-weight:500; padding:4px 6px; border-bottom:1px solid var(--line2)}
.sim-table td{padding:4px 6px; border-bottom:1px solid rgba(255,255,255,.04)}
.sim-table td.num{text-align:right; font-weight:600}
.sim-table .zero{color:var(--dim); font-weight:400}
.sim-table .has{color:var(--gold2)}

/* ---------- sections ---------- */
section{padding:34px 0 6px}
.sec-head{display:flex; align-items:baseline; justify-content:space-between; gap:16px; margin-bottom:16px}
.sec-head h2{font-size:22px; margin:0; font-weight:700; letter-spacing:.01em}
.sec-head h2 i{font-style:normal; color:var(--gold); margin-right:8px; font-weight:600; font-size:14px; letter-spacing:.08em; vertical-align:2px}
.sec-head p{margin:0; font-size:12.5px; color:var(--dim)}
.sec-note{font-size:12.5px; color:var(--dim); margin:12px 2px 0}

/* ---------- stats ---------- */
.stats{display:grid; grid-template-columns:repeat(3,1fr); gap:12px}
.stat{padding:18px 20px 16px; background:var(--panel); border:1px solid var(--line); border-radius:16px}
.stat-label{font-size:12px; color:var(--muted); letter-spacing:.05em}
.stat-value{font-size:30px; font-weight:800; letter-spacing:-.01em; margin:4px 0 2px; color:#fbf6ec}
.stat-value span{font-size:13px; font-weight:600; color:var(--muted); margin-left:4px; letter-spacing:0}
.stat-sub{font-size:12px; color:var(--dim)}

/* ---------- tier table ---------- */
.table-wrap{overflow-x:auto; border:1px solid var(--line); border-radius:18px; background:var(--panel)}
.tier-table{width:100%; border-collapse:collapse; font-size:13.5px; min-width:820px}
.tier-table th{font-size:11.5px; color:var(--dim); font-weight:600; text-align:left; letter-spacing:.06em; padding:13px 16px; border-bottom:1px solid var(--line2); white-space:nowrap}
.tier-table td{padding:14px 16px; border-bottom:1px solid var(--line2); vertical-align:middle}
.tier-table tr:last-child td{border-bottom:none}
.tier-table tr.total td{background:rgba(245,198,107,.06); font-weight:600}
.tier-badge{display:inline-block; padding:4px 10px; border-radius:8px; font-weight:700; font-size:12.5px; white-space:nowrap; border:1px solid transparent}
.t1{color:#2a1a05; background:linear-gradient(120deg,#ffe3a8,#f0b755)}
.t2{color:#dfe6f2; background:rgba(190,205,230,.14); border-color:rgba(190,205,230,.25)}
.t3{color:#f0c9a4; background:rgba(214,130,70,.13); border-color:rgba(214,130,70,.25)}
.t4,.t5,.t6{color:#c5ccd8; background:rgba(255,255,255,.05); border-color:var(--line)}
.tier-table .cond{color:#cfc9be; font-size:13px}
.tier-table .num{text-align:right; white-space:nowrap; font-weight:600; color:#ece6db}
.tier-table th.num{text-align:right}
.tier-table .num small{display:block; font-weight:400; font-size:10.5px; color:var(--dim); margin-top:2px}
.ev{color:var(--gold2)!important}
.prob-cell{min-width:190px}
.prob-main{font-weight:700; font-size:13.5px; color:#fbf6ec; white-space:nowrap}
.prob-sub{font-size:11.5px; color:var(--muted); margin-top:1px}
.pbar{height:4px; border-radius:4px; background:rgba(255,255,255,.07); margin-top:7px; overflow:hidden; max-width:180px}
.pbar i{display:block; height:100%; border-radius:4px; background:linear-gradient(90deg,#e23a3f,#f5c66b)}

/* ---------- calibration ---------- */
.calib{padding:6px 20px; border:1px solid var(--line); border-radius:18px; background:var(--panel)}
.calib-row{display:grid; grid-template-columns:78px 1fr 1fr 1.4fr 60px; align-items:center; gap:14px; padding:15px 0; border-bottom:1px solid var(--line2)}
.calib-row:last-child{border-bottom:none}
.calib-name{font-weight:700; color:var(--gold2)}
.calib-num span{display:block; font-size:11px; color:var(--dim)}
.calib-num b{font-size:19px; font-weight:700}
.calib-num em{font-style:normal; font-size:11px; color:var(--muted); margin-left:3px}
.calib-bar{height:7px; border-radius:6px; background:rgba(255,255,255,.07); overflow:hidden}
.calib-bar i{display:block; height:100%; background:linear-gradient(90deg,#e23a3f,#ff9a6a)}
.calib-bar i.blue{background:linear-gradient(90deg,#2a6fe8,#7fb6ff)}
.calib-ratio{font-weight:700; text-align:right; color:#fbf6ec}

/* ---------- heatmap ---------- */
.heat-grid{display:grid; grid-template-columns:1fr 1fr; gap:14px}
.heat-card{padding:20px 20px 18px; background:var(--panel); border:1px solid var(--line); border-radius:18px}
.heat-head{display:flex; justify-content:space-between; align-items:baseline; margin-bottom:14px}
.heat-head h3{margin:0; font-size:15px; font-weight:700}
.heat-head span{font-size:11.5px; color:var(--dim)}
.hgrid{display:grid; gap:6px}
.hgrid.red{grid-template-columns:repeat(11,1fr)}
.hgrid.blue{grid-template-columns:repeat(8,1fr)}
.hcell{border-radius:8px; padding:6px 2px 5px; text-align:center; border:1px solid rgba(255,255,255,.06); min-width:0}
.hcell b{display:block; font-size:13px; font-weight:700; color:#fff}
.hcell span{display:block; font-size:9.5px; color:rgba(255,255,255,.72); line-height:1.2}
.heat-foot{display:flex; flex-wrap:wrap; gap:8px 16px; margin-top:13px; font-size:12px; color:var(--muted); align-items:center}
.mini-tag{display:inline-flex; align-items:center; gap:5px; font-weight:700; color:#ffb3a8; background:rgba(226,58,63,.14); border:1px solid rgba(226,58,63,.25); border-radius:7px; padding:1px 7px; margin-right:4px}
.mini-tag em{font-style:normal; font-weight:500; font-size:10.5px; opacity:.8}
.mini-tag.cold{color:#b9c2d0; background:rgba(255,255,255,.05); border-color:var(--line)}
.mini-tag.blue-t{color:#a9cbff; background:rgba(63,140,255,.15); border-color:rgba(63,140,255,.3)}
.mini-tag.blue-c{color:#b9c2d0; background:rgba(255,255,255,.05); border-color:var(--line)}

/* ---------- draw table ---------- */
.draw-scroll{max-height:580px; overflow:auto; border:1px solid var(--line); border-radius:18px; background:var(--panel)}
.draw-table{width:100%; border-collapse:collapse; font-size:13px; min-width:760px}
.draw-table thead th{position:sticky; top:0; z-index:2; background:#13151d; color:var(--dim); font-size:11.5px; font-weight:600; letter-spacing:.05em; text-align:left; padding:11px 16px; border-bottom:1px solid var(--line); white-space:nowrap}
.draw-table td{padding:8px 16px; border-bottom:1px solid rgba(255,255,255,.042); vertical-align:middle}
.draw-table tr:hover td{background:rgba(245,198,107,.045)}
.draw-table td.issue{font-weight:700; color:var(--gold2); letter-spacing:.02em}
.draw-table td.date{color:var(--muted); white-space:nowrap; font-size:12.5px}
.draw-table td.prize-col{white-space:nowrap; font-weight:600; color:#e6e0d5; font-size:12.5px}
.draw-table td.prize-col small{color:var(--dim); font-weight:400; margin-left:6px; font-size:11.5px}
.draw-table .void{color:var(--dim); font-weight:400}
.draw-table tr.win td{background:rgba(245,198,107,.05)}
.draw-table td.hits{white-space:nowrap; color:#cfc9be; font-size:12.5px}
.ledger-scroll{max-height:none}
.tier-badge.t0{color:var(--muted); background:rgba(255,255,255,.05); border-color:var(--line)}
.mini-balls{display:flex; align-items:center; gap:4px; flex-wrap:nowrap}
.mini-balls .ball-sep{height:18px; margin:0 1px}
.mini-tag-inline{font-weight:700}

/* ---------- backtest ---------- */
.bt-card{padding:22px 24px; border:1px solid var(--line); border-radius:18px; background:linear-gradient(140deg, rgba(78,203,143,.07), rgba(255,255,255,.03) 45%)}
.bt-top{display:grid; grid-template-columns:repeat(5,1fr); gap:12px; margin-bottom:16px}
.bt-num small{display:block; font-size:11.5px; color:var(--dim); letter-spacing:.03em}
.bt-num b{display:block; font-size:24px; font-weight:800; margin-top:2px; color:#fbf6ec}
.bt-num b.gold{color:var(--gold2)}
.bt-num b.green{color:var(--green)}
.bt-num em{font-style:normal; font-size:11.5px; color:var(--muted)}
.bt-chips{display:flex; flex-wrap:wrap; gap:8px}
.hit-chip{font-size:12px; padding:5px 10px; border-radius:8px; background:rgba(255,255,255,.05); border:1px solid var(--line2); color:#cfc7b8}
.hit-chip b{color:var(--gold2); margin-right:4px; font-weight:600}
.hit-chip.t5{background:rgba(245,198,107,.10); border-color:rgba(245,198,107,.30); color:#f2dfb8}
.hit-chip.t5 b{color:var(--gold)}

/* ---------- real strip ---------- */
.real-strip{margin-top:14px; border-radius:16px; border:1px solid var(--line); padding:15px 18px; background:rgba(255,255,255,.03)}
.real-strip.pending{border-style:dashed}
.real-strip.done{background:rgba(78,203,143,.07); border-color:rgba(78,203,143,.3)}
.real-head{display:flex; align-items:center; gap:9px; font-size:12.5px; color:#d7d0c3; font-weight:600}
.dot{width:7px; height:7px; border-radius:50%; background:var(--gold); box-shadow:0 0 0 4px rgba(245,198,107,.14); display:inline-block; flex:none}
.dot.ok{background:var(--green); box-shadow:0 0 0 4px rgba(78,203,143,.16)}
.real-body{display:flex; flex-wrap:wrap; align-items:center; gap:12px 18px; margin-top:11px}
.real-label{font-size:11.5px; color:var(--dim)}
.countdown{font-size:19px; font-weight:700; color:var(--gold2); letter-spacing:.02em}
.real-note{font-size:12px; color:var(--dim); flex-basis:100%}
.real-verdict{display:flex; align-items:baseline; gap:10px}
.real-verdict.win b{color:var(--gold2); font-size:16px}
.real-verdict.win span{color:var(--gold); font-weight:700}
.real-verdict.lose b{color:#cfc7b8}
.real-verdict.lose span{font-size:12.5px; color:var(--dim)}

/* ---------- method ---------- */
.method-grid{display:grid; grid-template-columns:repeat(3,1fr); gap:14px}
.method{padding:20px 20px 18px; background:var(--panel); border:1px solid var(--line); border-radius:16px}
.method h3{margin:0 0 8px; font-size:14px; font-weight:700; color:var(--gold2)}
.method p{margin:0; font-size:12.8px; color:#c3bccf; color:#c6c0b6}
.method p + p{margin-top:8px}
.formula{font-family:"SF Mono",Menlo,Consolas,monospace; font-size:12px; color:#e9d9b6; background:rgba(0,0,0,.28); border:1px solid var(--line2); border-radius:8px; padding:8px 10px; margin:8px 0; overflow-x:auto; white-space:nowrap}
.disclaimer{margin:26px 0 0; padding:16px 20px; border-radius:14px; border:1px solid rgba(226,58,63,.26); background:rgba(226,58,63,.08); font-size:12.5px; color:#dcbdb0}
.disclaimer b{color:#ffd2bf}
footer{padding:26px 0 46px; color:var(--dim); font-size:12px; display:flex; justify-content:space-between; gap:12px; flex-wrap:wrap}

html,body{overflow-x:hidden}
html{-webkit-text-size-adjust:100%}
body{-webkit-tap-highlight-color:transparent}
section{scroll-margin-top:56px}
.toc{position:sticky; top:0; z-index:30; display:flex; gap:6px; overflow-x:auto; -webkit-overflow-scrolling:touch; scrollbar-width:none; margin:0 -24px 12px; padding:8px 24px; background:rgba(7,8,12,.84); backdrop-filter:blur(12px); -webkit-backdrop-filter:blur(12px); border-bottom:1px solid var(--line2)}
.toc::-webkit-scrollbar{display:none}
.toc a{flex:none; font-size:12px; color:#d3cbbd; padding:5px 12px; border-radius:999px; border:1px solid var(--line2); background:rgba(255,255,255,.035); white-space:nowrap; text-decoration:none}
.toc a:active{background:rgba(245,198,107,.2); color:var(--gold2)}

@media (max-width: 920px){
  .hero{grid-template-columns:1fr}
  .hero-left{border-right:none; border-bottom:1px dashed rgba(255,255,255,.14)}
  .stats{grid-template-columns:repeat(2,1fr)}
  .heat-grid{grid-template-columns:1fr}
  .method-grid{grid-template-columns:1fr}
  .bt-top{grid-template-columns:repeat(3,1fr)}
  .calib-row{grid-template-columns:64px 1fr 1fr 56px}
  .calib-bar{display:none}
}
@media (max-width: 620px){
  .wrap{padding:0 14px}
  .top{padding:26px 0 14px}
  .eyebrow{font-size:10px; letter-spacing:.13em; line-height:1.5}
  h1{font-size:29px; margin:10px 0 10px; line-height:1.2}
  .lede{font-size:13.5px; line-height:1.65; margin-bottom:14px}
  .chips{gap:6px}
  .chip{font-size:11px; padding:5px 10px; line-height:1.45}
  .notice{font-size:11.5px; padding:8px 11px; line-height:1.6; margin-top:12px; display:block}
  .toc{margin:0 -14px 12px; padding:7px 14px; gap:5px}
  .toc a{font-size:11.5px; padding:5px 10px}

  /* hero */
  .hero{border-radius:18px}
  .hero-left,.hero-right{padding:18px 15px 16px}
  .hero-kicker{font-size:11px; letter-spacing:.04em; gap:8px; align-items:flex-start; line-height:1.5}
  .hero-kicker i{margin-top:5px}
  .hero-title{font-size:17px; margin:8px 0 4px}
  .hero-sub{font-size:12px; margin-bottom:14px; line-height:1.6}
  .balls{gap:5px; flex-wrap:wrap}
  .ball{width:33px; height:33px; font-size:13.5px}
  .ball.sm{width:25px; height:25px; font-size:11px}
  .ball-sep{height:20px; margin:0 2px}
  .ticket-meta{gap:6px; margin-top:13px}
  .ticket-meta span{font-size:10.5px; padding:3px 8px}
  .odds-row{grid-template-columns:repeat(3,1fr); gap:6px; margin-top:12px}
  .odds{padding:8px 7px; border-radius:10px}
  .odds small{font-size:9.5px; letter-spacing:0; white-space:nowrap}
  .odds b{font-size:11.5px; white-space:nowrap; letter-spacing:-.03em; line-height:1.5}
  .odds em{font-size:9px; line-height:1.35; margin-top:1px}

  .game-head{flex-direction:column; align-items:flex-start; gap:3px; margin-bottom:11px}
  .game-head h2{font-size:14.5px}
  .game-head span{font-size:10.5px}
  .btns{gap:8px}
  .btns .btn{flex:1; padding:11px 8px; font-size:13px; text-align:center}
  .sim-out{padding:12px 12px; min-height:150px}
  .sim-hint{font-size:12.5px}
  .sim-note,.sim-tag{font-size:11px}
  .sim-table{font-size:11px}
  .sim-table th,.sim-table td{padding:3px 3px}
  .sim-table th{font-size:10px}
  .verdict{font-size:14px; flex-wrap:wrap; gap:6px 10px}
  .verdict.lose span{flex-basis:100%; font-size:11.5px}
  .real-strip{padding:12px 13px; border-radius:14px}
  .real-head{font-size:11.5px; align-items:flex-start; line-height:1.5}
  .real-head .dot{margin-top:5px}
  .countdown{font-size:18px}
  .real-body{gap:8px 12px}
  .real-note{font-size:11px; line-height:1.55}

  /* sections */
  section{padding:26px 0 4px}
  .sec-head{flex-direction:column; align-items:flex-start; justify-content:flex-start; gap:5px; margin-bottom:12px}
  .sec-head h2{font-size:19px; line-height:1.35}
  .sec-head h2 i{font-size:12px; margin-right:6px; vertical-align:1px}
  .sec-head p{font-size:11px; line-height:1.5}
  .sec-note{font-size:11px; line-height:1.65; margin-top:10px}

  .stats{gap:8px}
  .stat{padding:13px 12px 11px; border-radius:13px}
  .stat-label{font-size:10.5px}
  .stat-value{font-size:22px; margin:2px 0 1px}
  .stat-value span{font-size:11px}
  .stat-sub{font-size:10px; line-height:1.45}

  /* tier cards */
  .table-wrap{overflow:visible; border:none; background:transparent; border-radius:0}
  .tier-table{min-width:0; display:block; font-size:12px}
  .tier-table thead{display:none}
  .tier-table tbody{display:block}
  .tier-table tr{display:grid; grid-template-columns:minmax(0,1.15fr) minmax(0,1fr); grid-template-areas:"name amt" "cond amt" "prob prob" "combos ev"; gap:5px 10px; padding:13px 14px 12px; margin-bottom:8px; border:1px solid var(--line); border-radius:14px; background:var(--panel)}
  .tier-table tr:last-child{margin-bottom:0}
  .tier-table tr.total{background:rgba(245,198,107,.07); border-color:rgba(245,198,107,.25)}
  .tier-table td{display:block; padding:0; border:none; text-align:left!important; white-space:normal; min-width:0}
  .tier-table td::before{content:attr(data-label); display:block; font-size:9.5px; color:var(--dim); font-weight:500; letter-spacing:.02em; line-height:1.4; margin-bottom:1px}
  .tier-table td.tier-name-cell::before,.tier-table td.cond::before{display:none}
  .tier-table td.tier-name-cell{grid-area:name}
  .tier-table td.cond{grid-area:cond; font-size:11.5px; line-height:1.45; align-self:start}
  .tier-table td.amt{grid-area:amt; text-align:right!important; align-self:start; font-size:13.5px; line-height:1.4}
  .tier-table td.amt small{font-size:9.5px; margin-top:1px}
  .tier-table td.prob-cell{grid-area:prob; min-width:0; margin-top:5px; padding-top:7px!important; border-top:1px dashed var(--line2)}
  .tier-table td.prob-cell .prob-main{font-size:13.5px}
  .tier-table td.prob-cell .pbar{max-width:none; margin-top:6px}
  .tier-table td.combos{grid-area:combos; font-size:12.5px; text-align:left!important}
  .tier-table td.ev{grid-area:ev; font-size:12.5px}

  /* calibration */
  .calib{padding:2px 14px; border-radius:14px}
  .calib-row{grid-template-columns:auto minmax(0,1fr) minmax(0,1fr) 52px; grid-template-areas:"name n1 n2 ratio" "name bar bar bar"; gap:3px 8px; padding:13px 0; align-items:center}
  .calib-name{grid-area:name; font-size:12.5px; align-self:start; padding-top:12px; white-space:nowrap}
  .calib-row > .calib-num:nth-child(2){grid-area:n1}
  .calib-row > .calib-num:nth-child(3){grid-area:n2}
  .calib-row .calib-bar{grid-area:bar; display:block; height:5px}
  .calib-ratio{grid-area:ratio; font-size:13.5px; text-align:right}
  .calib-num span{font-size:10px}
  .calib-num b{font-size:16px}
  .calib-num em{display:none}

  /* backtest & ledger stats */
  .bt-card{padding:15px 13px; border-radius:14px}
  .bt-top{grid-template-columns:1fr 1fr; gap:12px 10px; margin-bottom:13px}
  .bt-num small{font-size:10.5px}
  .bt-num b{font-size:21px}
  .bt-num em{font-size:10px}
  .bt-chips{display:grid; grid-template-columns:1fr 1fr; gap:6px}
  .hit-chip{font-size:10.5px; padding:5px 8px}

  /* heatmap */
  .heat-card{padding:15px 13px 13px; border-radius:14px}
  .heat-head{margin-bottom:11px}
  .heat-head h3{font-size:14px}
  .heat-head span{font-size:10px}
  .hgrid{gap:5px}
  .hgrid.red{grid-template-columns:repeat(6,1fr)}
  .hgrid.blue{grid-template-columns:repeat(4,1fr)}
  .hcell{padding:5px 2px 4px; border-radius:7px}
  .hcell b{font-size:12px}
  .hcell span{font-size:9px}
  .heat-foot{margin-top:11px; gap:6px 12px; font-size:11px}

  /* mobile card tables */
  .draw-scroll{max-height:540px; border-radius:14px; -webkit-overflow-scrolling:touch}
  .draw-table{min-width:0; display:block; font-size:12px}
  .draw-table thead{display:none}
  .draw-table tbody{display:block}
  .draw-table tr{display:grid; grid-template-columns:minmax(0,1fr) auto; grid-template-areas:"issue date" "balls balls" "first second"; gap:4px 8px; padding:10px 13px; border-bottom:1px solid rgba(255,255,255,.06)}
  .draw-table tr:hover td{background:transparent}
  .draw-table td{padding:0; border:none; display:block; white-space:normal}
  .draw-table td.issue{grid-area:issue; font-size:13px}
  .draw-table td.date{grid-area:date; text-align:right; font-size:11px; align-self:center}
  .draw-table td.balls-cell{grid-area:balls; padding:2px 0 1px}
  .draw-table td.prize-col{font-size:11.5px; font-weight:600; white-space:normal; line-height:1.45}
  .draw-table td.prize-col::before{content:attr(data-label) " "; color:var(--dim); font-weight:400; font-size:10.5px}
  .draw-table td.prize-col small{display:block; margin-left:0; font-size:10.5px; line-height:1.35}
  .draw-table td.prize-1{grid-area:first}
  .draw-table td.prize-2{grid-area:second; text-align:right}
  .draw-table .mini-balls{gap:3px}
  .draw-table .mini-balls .ball-sep{margin:0}
  .draw-table tr.win{background:rgba(245,198,107,.06)}
  .draw-table tr.win td{background:transparent}

  .ledger-scroll{max-height:none; border-radius:14px}
  .ledger-table tr{grid-template-columns:minmax(0,1fr) auto; grid-template-areas:"issue result" "date result" "ticket ticket" "draw draw" "hits prize"; gap:3px 10px; padding:12px 13px}
  .ledger-table td.issue{grid-area:issue}
  .ledger-table td.date{grid-area:date; text-align:left; align-self:start; font-size:11px}
  .ledger-table td.ticket-balls-cell{grid-area:ticket; padding-top:6px}
  .ledger-table td.draw-balls-cell{grid-area:draw; padding-top:2px}
  .ledger-table td.ticket-balls-cell::before,.ledger-table td.draw-balls-cell::before{content:attr(data-label); display:block; font-size:9.5px; color:var(--dim); margin-bottom:2px}
  .ledger-table td.hits{grid-area:hits; white-space:normal; font-size:11.5px; padding-top:5px}
  .ledger-table td.hits::before{content:attr(data-label) "："; color:var(--dim); font-weight:400}
  .ledger-table td.result-cell{grid-area:result; text-align:right; align-self:start}
  .ledger-table td.result-cell::before{content:attr(data-label); display:block; font-size:9.5px; color:var(--dim); margin-bottom:2px; font-weight:400}
  .ledger-table td.prize-col{grid-area:prize; text-align:right; align-self:end; font-size:12px}
  .ledger-table td.prize-col::before{content:attr(data-label) " "; color:var(--dim); font-weight:400; font-size:10.5px}
  .ledger-table td.prize-col small{display:inline; margin-left:0}

  /* method */
  .method{padding:15px 14px 13px; border-radius:14px; min-width:0}
  .method h3{font-size:13.5px}
  .method p{font-size:12px; line-height:1.75}
  .formula{font-size:11px; white-space:normal; overflow-wrap:anywhere; line-height:1.7; padding:8px 9px; max-width:100%}
  .disclaimer{padding:13px 14px; font-size:11.5px; line-height:1.7; margin-top:18px}
  footer{padding:20px 0 34px; font-size:10.5px; flex-direction:column; gap:5px; line-height:1.6}
}'''

JS = r'''
(function(){
  const S = JSON.parse(document.getElementById('report-data').textContent);
  const TIER_NAME = {1:'一等奖',2:'二等奖',3:'三等奖',4:'四等奖',5:'五等奖',6:'六等奖'};
  const FIXED = {3:3000,4:200,5:10,6:5};
  const $ = id => document.getElementById(id);

  function pad2(n){ return String(n).padStart(2,'0'); }
  function money(n){ return '¥' + Math.round(n).toLocaleString('zh-CN'); }
  function ballHTML(n, color, sm){
    return '<span class="ball ' + color + (sm ? ' sm' : '') + '">' + pad2(n) + '</span>';
  }
  function drawOnce(){
    const pool = Array.from({length:33}, (_,i)=>i+1);
    const reds = [];
    for(let i=0;i<6;i++){
      const j = i + Math.floor(Math.random() * (33 - i));
      const t = pool[i]; pool[i] = pool[j]; pool[j] = t;
      reds.push(pool[i]);
    }
    reds.sort((a,b)=>a-b);
    return {reds: reds, blue: 1 + Math.floor(Math.random() * 16)};
  }
  function tierOf(aRed, aBlue, wRed, wBlue){
    const set = new Set(wRed);
    let hit = 0;
    for(const x of aRed){ if(set.has(x)) hit++; }
    const blue = (aBlue === wBlue);
    if(hit === 6 && blue) return 1;
    if(hit === 6) return 2;
    if(hit === 5 && blue) return 3;
    if(hit === 5 || (hit === 4 && blue)) return 4;
    if(hit === 4 || (hit === 3 && blue)) return 5;
    if(blue) return 6;
    return 0;
  }
  function prizeOf(tier, w){
    if(tier === 1) return S.floatAvg.first;
    if(tier === 2) return S.floatAvg.second;
    return FIXED[tier] || 0;
  }
  function winnerBalls(w){
    return w.reds.map(n => ballHTML(n,'red')).join('') +
      '<span class="ball-sep"></span>' + ballHTML(w.blue,'blue');
  }

  let busy = false;

  // ---- 模拟开奖 1 次 ----
  $('btnSim').addEventListener('click', function(){
    if(busy) return;
    busy = true;
    const out = $('simOut');
    const w = drawOnce();
    const t = tierOf(S.ticket.reds, S.ticket.blue, w.reds, w.blue);
    let verdict;
    if(t){
      const prize = prizeOf(t, w);
      verdict = '<div class="verdict win fade-up" style="animation-delay:.55s"><b>中得 ' + TIER_NAME[t] + '</b><span>' + money(prize) + '</span></div>';
    } else {
      verdict = '<div class="verdict lose fade-up" style="animation-delay:.55s"><b>未中奖</b><span>红球命中不足且蓝球未中，未达六等奖条件</span></div>';
    }
    let html = '<div class="sim-tag">模拟开奖结果 · 第 ' + S.ticket.issue + ' 期（随机模拟）</div>' +
      '<div class="balls">' + winnerBalls(w) + '</div>' + verdict +
      '<div class="sim-note">挑战票：红 ' + S.ticket.reds.map(pad2).join(' ') + ' + 蓝 ' + pad2(S.ticket.blue) + '；浮动奖按 2026 单注加权均值计。</div>';
    out.innerHTML = html;
    out.querySelectorAll('.ball').forEach(function(el, i){
      el.classList.add('pop');
      el.style.animationDelay = (i * 65) + 'ms';
    });
    setTimeout(function(){ busy = false; }, 850);
  });

  // ---- 模拟 10 万次 ----
  $('btnMany').addEventListener('click', function(){
    if(busy) return;
    busy = true;
    const btn = $('btnMany');
    btn.disabled = true;
    const out = $('simOut');
    out.innerHTML = '<div class="sim-tag">正在模拟 100,000 期独立开奖…</div>';
    setTimeout(function(){
      const N = 100000;
      const cnt = {0:0,1:0,2:0,3:0,4:0,5:0,6:0};
      for(let k=0;k<N;k++){
        const w = drawOnce();
        cnt[tierOf(S.ticket.reds, S.ticket.blue, w.reds, w.blue)]++;
      }
      const exp = {}; let pAny = 0;
      for(const k in S.probs){ pAny += S.probs[k]; }
      let rows = '';
      for(let t=1;t<=6;t++){
        const c = cnt[t];
        rows += '<tr><td>' + TIER_NAME[t] + '</td>' +
          '<td class="num ' + (c ? 'has' : 'zero') + '">' + c.toLocaleString('zh-CN') + '</td>' +
          '<td class="num">' + ((c / N) * 100).toFixed(5) + '%</td>' +
          '<td class="num">' + ((S.probs[t]) * 100 < 0.001 ? ((S.probs[t]) * 100).toFixed(7) : ((S.probs[t]) * 100).toFixed(5)) + '%</td>' +
          '<td class="num">' + (S.probs[t] * N).toFixed(2) + '</td></tr>';
      }
      rows += '<tr><td>未中奖</td><td class="num zero">' + cnt[0].toLocaleString('zh-CN') + '</td>' +
        '<td class="num">' + ((cnt[0] / N) * 100).toFixed(4) + '%</td>' +
        '<td class="num">' + ((1 - pAny) * 100).toFixed(4) + '%</td>' +
        '<td class="num">' + ((1 - pAny) * N).toFixed(0) + '</td></tr>';
      const topTier = [1,2,3,4,5,6].find(t => cnt[t] > 0) || 0;
      const summary = topTier
        ? '10 万次里最高中到 <b style="color:var(--gold2)">' + TIER_NAME[topTier] + '</b>（' + cnt[topTier] + ' 次）'
        : '10 万次里没有中过三等奖及以上';
      out.innerHTML = '<div class="sim-tag">模拟 100,000 期 · 同一注挑战票的奖级分布</div>' +
        '<table class="sim-table"><thead><tr><th>奖级</th><th style="text-align:right">模拟次数</th><th style="text-align:right">模拟占比</th><th style="text-align:right">理论概率</th><th style="text-align:right">理论期望次数</th></tr></thead><tbody>' +
        rows + '</tbody></table>' +
        '<div class="sim-note">' + summary + '；一等奖共 ' + cnt[1] + ' 次（理论期望 ' + (S.probs[1] * N).toFixed(4) + ' 次）。</div>';
      btn.disabled = false;
      busy = false;
    }, 40);
  });

  // ---- 倒计时 ----
  const cd = $('countdown');
  if(cd){
    const target = new Date(S.ticket.date + 'T21:15:00+08:00').getTime();
    function tick(){
      const now = Date.now();
      let d = target - now;
      if(d <= 0){
        cd.textContent = '已进入开奖时段，等待官方号码公布';
        return;
      }
      const day = Math.floor(d / 86400000); d -= day * 86400000;
      const hr = Math.floor(d / 3600000); d -= hr * 3600000;
      const min = Math.floor(d / 60000); d -= min * 60000;
      const sec = Math.floor(d / 1000);
      cd.textContent = '约 ' + day + ' 天 ' + hr + ' 小时 ' + pad2(min) + ' 分 ' + pad2(sec) + ' 秒';
    }
    tick();
    setInterval(tick, 1000);
  }
})();
'''


HTML_TMPL = r'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="format-detection" content="telephone=no,email=no">
<meta name="theme-color" content="#07080c">
<meta name="description" content="双色球 2026 年度数据盘点：6 个奖级中奖概率、150 期开奖号码与每期一注随机挑战，开奖后逐期核验。仅供娱乐与概率科普。">
<meta property="og:type" content="website">
<meta property="og:title" content="双色球 2026 年度盘点 · 每期一注挑战">
<meta property="og:description" content="6 个奖级中奖概率、150 期开奖号码与每期一注随机挑战，开奖后逐期核验。仅供娱乐。">
<meta property="og:image" content="cover.svg">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="cover.svg">
<title>双色球 2026 年度数据盘点 &amp; 每期一注挑战</title>
<style>__CSS__</style>
</head>
<body>
<div class="wrap">

  <!-- ===================== HEADER ===================== -->
  <header class="top">
    <div class="eyebrow">CHINA WELFARE LOTTERY · 双色球 · 2026 年度数据</div>
    <h1>双色球 <span class="gold">2026</span> 年度盘点<br>与每期一注挑战</h1>
    <p class="lede">用 __N__ 期真实开奖数据核算 6 个奖级的中奖概率；并按“一次均匀随机摇奖”<b>每期开奖前</b>生成 1 注号码（生成后固定不变），<b>开奖后</b>逐期核对官方结果。当前挑战为第 __CUR_ISSUE__ 期（__CUR_DATE__ __CUR_WDAY__）。</p>
    <div class="chips">
      <span class="chip">数据区间 <b>__FIRST_ISSUE__ – __LAST_ISSUE__ 期</b>（__FIRST_DATE__ 至 __LAST_DATE__）</span>
      <span class="chip">当前挑战 <b>第 __CUR_ISSUE__ 期 · __CUR_DATE__ __CUR_WDAY__</b></span>
      <span class="chip">数据源 <b>500 彩票网历史开奖</b></span>
      <span class="chip">单注 <b>¥2</b> · 样本空间 <b>17,721,088</b> 种组合</span>
    </div>
    <div class="notice">仅供娱乐与概率科普：双色球每期开奖相互独立，历史号码与冷热统计不具备预测能力，切勿据此投注。</div>
  </header>

  <nav class="toc" aria-label="页面导航">
    <a href="#s-overview">概览</a>
    <a href="#s-prob">概率</a>
    <a href="#s-calib">校准</a>
    <a href="#s-backtest">回测</a>
    <a href="#s-ledger">流水账</a>
    <a href="#s-heat">热度</a>
    <a href="#s-draws">开奖表</a>
    <a href="#s-method">方法</a>
    <a href="learn.html">学习实验 →</a>
  </nav>

  <!-- ===================== HERO / GAME ===================== -->
  <div class="card hero">
    <div class="hero-left">
      <div class="hero-kicker"><i></i>当前挑战 · 第 __CUR_ISSUE__ 期 · __CUR_DATE__（__CUR_WDAY__）</div>
      <div class="hero-title">按“概率事件”生成的一注号码</div>
      <div class="hero-sub">红球 33 选 6（不放回）＋ 蓝球 16 选 1，等概率抽样；每个组合中一等奖的概率完全相同。每期 1 注，开奖前生成、公开记录、不可更改。</div>
      <div class="balls">__TICKET_BALLS__</div>
      <div class="ticket-meta">
        <span>单式 1 注 · ¥2</span>
        <span>生成方式：密码学安全随机数</span>
        <span>生成时间：__TICKET_AT__</span>
      </div>
      <div class="odds-row">
        <div class="odds"><small>一等奖概率</small><b>1 / 17,721,088</b><em>0.0000056%</em></div>
        <div class="odds"><small>任意奖级概率</small><b>1 / 14.9</b><em>6.709%</em></div>
        <div class="odds"><small>单注期望回报</small><b>¥__EV__</b><em>每投入 ¥2 约回收 49.0%</em></div>
      </div>
    </div>

    <div class="hero-right">
      <div class="game-head">
        <h2>小游戏 · 这一注会中吗？</h2>
        <span>随机模拟 / 100,000 期压力测试</span>
      </div>
      <div class="btns">
        <button class="btn primary" id="btnSim" type="button">模拟开奖 1 次</button>
        <button class="btn" id="btnMany" type="button">模拟 10 万次</button>
      </div>
      <div class="sim-out" id="simOut">
        <div class="sim-hint">点击「模拟开奖 1 次」，看看这一注在独立随机开奖下的结果；或点击「模拟 10 万次」，观察 6 个奖级的出现频率是否与理论概率吻合。</div>
        <div class="sim-note">模拟采用与真实摇奖相同的均匀抽样：33 选 6 红球、16 选 1 蓝球；一等奖按 2026 年单注加权均值 ¥__FC_AVG_WAN__ 万计。</div>
      </div>
      __REAL_BLOCK__
    </div>
  </div>

  <!-- ===================== 2026 OVERVIEW ===================== -->
  <section id="s-overview">
    <div class="sec-head">
      <h2><i>01</i>2026 年度开奖概览</h2>
      <p>第 26001 期起至最新一期，共 __N__ 期</p>
    </div>
    <div class="stats">__STAT_CARDS__</div>
    <p class="sec-note">口径：销量、奖池、一/二等奖注数及单注奖金均来自 500 彩票网历史开奖表；“单注加权均值”＝全年实际派奖总额 ÷ 中奖总注数。2026 年有 __ZERO_COUNT__ 期头奖空开（第 __ZERO_LIST__ 期）。</p>
  </section>

  <!-- ===================== PROBABILITY TABLE ===================== -->
  <section id="s-prob">
    <div class="sec-head">
      <h2><i>02</i>六个奖级 · 中奖概率与期望</h2>
      <p>组合数 / 17,721,088 · 单注 ¥2</p>
    </div>
    <div class="table-wrap">
      <table class="tier-table">
        <thead>
          <tr>
            <th>奖级</th>
            <th>中奖条件</th>
            <th class="num">中奖组合数</th>
            <th>单注中奖概率</th>
            <th class="num">2026 单注奖金</th>
            <th class="num">期望贡献 / 注</th>
          </tr>
        </thead>
        <tbody>
          __TIER_ROWS__
          <tr class="total">
            <td class="tier-name-cell"><span class="tier-badge t4">合计</span></td>
            <td class="cond">任意一个奖级</td>
            <td class="num combos" data-label="中奖组合数">__COMBOS_ANY__</td>
            <td class="prob-cell" data-label="单注中奖概率">
              <div class="prob-main">1 / __INV_ANY__</div>
              <div class="prob-sub">__P_ANY__%</div>
              <div class="pbar"><i style="width:100%"></i></div>
            </td>
            <td class="num amt" data-label="2026 单注奖金">—</td>
            <td class="num ev" data-label="期望贡献 / 注">¥__EV__</td>
          </tr>
        </tbody>
      </table>
    </div>
    <p class="sec-note">计算式：单注概率 = 该奖级中奖组合数 ÷ C(33,6)×16；浮动奖（一、二等奖）期望贡献按 2026 年单注加权均值计算；固定奖为三等奖 ¥3,000、四等奖 ¥200、五等奖 ¥10、六等奖 ¥5。合计期望贡献 ¥__EV__ 即每花 ¥2 买一注的数学期望回收，对应返还率 __RTP__%。</p>
  </section>

  <!-- ===================== CALIBRATION ===================== -->
  <section id="s-calib">
    <div class="sec-head">
      <h2><i>03</i>概率校准 · 理论 vs 2026 实际</h2>
      <p>以全年销量 ÷ 2 折算总注数</p>
    </div>
    <div class="calib">__CALIB__</div>
    <p class="sec-note">全年销量 ¥__SALES_YI__ 亿 ≈ __BETS_YI__ 亿注。按单注概率推算，一等奖理论应中 __EXP_FIRST__ 注、实际中出 __FC_TOTAL__ 注；二等奖理论 __EXP_SECOND__ 注、实际 __SC_TOTAL__ 注。实际值略低于理论值，可由抽样波动解释——头奖注数受热门号码集中投注影响，成簇波动本就大于标准泊松波动；这也从侧面印证了“单注概率固定、无法被选号技巧改变”。</p>
  </section>

  <!-- ===================== BACKTEST ===================== -->
  <section id="s-backtest">
    <div class="sec-head">
      <h2><i>04</i>把这一注放回 2026 年每一期</h2>
      <p>同一注号码（原始挑战票 26149）· 逐期投注 __BT_DRAWS__ 期 · 每期 ¥2</p>
    </div>
    <div class="bt-card">
      <div class="bt-top">
        <div class="bt-num"><small>投注期数 / 成本</small><b>__BT_DRAWS__ 期</b><em>¥__BT_COST__</em></div>
        <div class="bt-num"><small>中奖次数</small><b class="gold">__BT_HITS__ 次</b><em>期望 __BT_EXP_HITS__ 次</em></div>
        <div class="bt-num"><small>累计奖金</small><b class="green">¥__BT_WON__</b><em>以各期实际浮动奖计</em></div>
        <div class="bt-num"><small>投入回报率</small><b>__BT_ROI__%</b><em>期望 __BT_EXP_ROI__%</em></div>
        <div class="bt-num"><small>最高奖级</small><b>__BT_BEST__</b><em>无一等奖</em></div>
      </div>
      <div class="bt-chips">__BT_CHIPS__</div>
    </div>
    <p class="sec-note">回测规则：把原始挑战票（第 26149 期的同一注号码）的红球与蓝球分别与 2026 年此前每一期开奖号码比对，按 calcTier 规则判定奖级；一、二等奖按当期真实单注奖金计，固定奖按规则计。__BT_DRAWS__ 期共命中 __BT_HITS__ 次（多为蓝球命中的六等奖），符合“每次约 6.7% 中奖率”的长期频率；小奖可以回本一小部分，头奖依旧遥不可及。</p>
  </section>

  <!-- ===================== CHALLENGE LEDGER ===================== -->
  <section id="s-ledger">
    <div class="sec-head">
      <h2><i>05</i>每期一注挑战流水账</h2>
      <p>每期开奖前生成 1 注 · 开奖后按官方号码核对 · 共 __LG_N__ 期（已核验 __LG_DONE__ 期）</p>
    </div>
    __LEDGER_STATS__
    <div class="draw-scroll ledger-scroll">
      <table class="draw-table ledger-table">
        <thead>
          <tr>
            <th>期号</th>
            <th>开奖日期</th>
            <th>挑战票（红 6 + 蓝 1）</th>
            <th>开奖号码</th>
            <th>命中</th>
            <th>结果</th>
            <th>奖金</th>
          </tr>
        </thead>
        <tbody>__LEDGER_ROWS__</tbody>
      </table>
    </div>
    <p class="sec-note">规则：每期开奖前用系统密码学安全随机数（<code>secrets</code>）生成 1 注——33 选 6 不放回 + 16 选 1——写入账本后固定不变；开奖后由自动任务核对官方开奖并逐期累计。号码完全均匀随机，不参考冷热、遗漏或任何“策略”；长期看中奖次数与投入回报会逼近理论期望（约每 14.9 期中小奖 1 次、回报率约 49%），这正是随机性本身的样子。</p>
  </section>

  <!-- ===================== HEATMAP ===================== -->
  <section id="s-heat">
    <div class="sec-head">
      <h2><i>06</i>2026 年号码出现频次</h2>
      <p>__N__ 期 · 红球理论均值 __RED_EXP__ 次 · 蓝球理论均值 __BLUE_EXP__ 次</p>
    </div>
    <div class="heat-grid">
      <div class="heat-card">
        <div class="heat-head"><h3>红球 1 – 33</h3><span>每期开 6 个 · 共 __N__ 期</span></div>
        <div class="hgrid red">__RED_HEAT__</div>
        <div class="heat-foot">
          <span>最热：__RED_TOP__</span>
          <span>最冷：__RED_BOTTOM__</span>
        </div>
      </div>
      <div class="heat-card">
        <div class="heat-head"><h3>蓝球 1 – 16</h3><span>每期开 1 个 · 共 __N__ 期</span></div>
        <div class="hgrid blue">__BLUE_HEAT__</div>
        <div class="heat-foot">
          <span>最热：__BLUE_TOP__</span>
          <span>最冷：__BLUE_BOTTOM__</span>
        </div>
      </div>
    </div>
    <p class="sec-note">热度仅作展示：在独立随机模型中，每个红球每期以 6/33 的概率被抽中，每个蓝球以 1/16 的概率被抽中；冷热偏离属于正常的抽样波动，下一期出现概率不会因“太冷该回补”或“太热会延续”而改变。</p>
  </section>

  <!-- ===================== ALL DRAWS ===================== -->
  <section id="s-draws">
    <div class="sec-head">
      <h2><i>07</i>2026 年全部开奖号码</h2>
      <p>共 __N__ 期 · 倒序排列 · 可滚动查看</p>
    </div>
    <div class="draw-scroll">
      <table class="draw-table">
        <thead>
          <tr>
            <th>期号</th>
            <th>开奖日期</th>
            <th>开奖号码（红球 6 + 蓝球 1）</th>
            <th>一等奖</th>
            <th>二等奖</th>
          </tr>
        </thead>
        <tbody>__DRAW_ROWS__</tbody>
      </table>
    </div>
    <p class="sec-note">“空开”表示当期中出一等奖 0 注；单注奖金为对应期次的实际金额。数据由 500 彩票网历史开奖页面抓取整理。</p>
  </section>

  <!-- ===================== METHOD ===================== -->
  <section id="s-method">
    <div class="sec-head">
      <h2><i>08</i>方法说明</h2>
      <p>概率模型与生成口径</p>
    </div>
    <div class="method-grid">
      <div class="method">
        <h3>① 样本空间与概率</h3>
        <p>红球从 33 个号码中无放回抽取 6 个，蓝球从 16 个号码中抽取 1 个：</p>
        <div class="formula">|Ω| = C(33,6) × 16 = 1,107,568 × 16 = 17,721,088</div>
        <p>一等奖对应唯一组合（6 红 + 1 蓝），故 P(一等奖) = 1 / 17,721,088 ≈ 0.0000056%。二等奖对应 15 个组合（蓝球取非开奖号），P = 15 / 17,721,088 ≈ 1 / 1,181,406。</p>
      </div>
      <div class="method">
        <h3>② 挑战号码如何“算”出来</h3>
        <p>在等概率模型下，每个组合的中奖概率完全相同，任何历史统计都无法让某个组合更容易中奖。因此本页按概率模型本身来选号：用操作系统密码学安全随机数完成一次“完整摇奖”——33 选 6 不放回 + 16 选 1，升序展示，生成后固定不变。</p>
        <p>没有采用冷热加权、遗漏补号等策略——它们不会改变中奖概率，只会让组合偏离均匀分布。</p>
      </div>
      <div class="method">
        <h3>③ 模拟与回测口径</h3>
        <p>“模拟开奖”按同一概率模型独立抽号并与挑战票比对；“模拟 10 万次”统计同一注票在 10 万期独立开奖下的奖级频率，应与理论概率吻合。“回测”把该票代入 2026 年每期真实号码，浮动奖用当期实际单注奖金，固定奖按规则计。</p>
        <p>每期开奖前由 <code>challenge_period.py</code> 生成下一期挑战票并写入账本，开奖后自动核验官方结果并刷新本页（每周二、四、日开奖）。</p>
      </div>
    </div>
    <div class="disclaimer">
      <b>理性购彩提示：</b>双色球开奖为相互独立的随机事件，每期号码不受历史影响；本页面所有统计、模拟与“挑战一注”仅用于概率科普与娱乐，不构成任何投注建议。单注期望回报长期低于投注金额（2026 年口径约 49%），请勿将本页号码用于实际投注或据此加大投入。
    </div>
  </section>

  <footer>
    <span>数据源：500 彩票网 · 双色球历史开奖 · 页面生成于 __GENERATED_AT__</span>
    <span>娱乐用途 · 不代表预测 · 切勿据此投注</span>
  </footer>
</div>

<script id="report-data" type="application/json">__JS_DATA__</script>
<script>__JS__</script>
</body>
</html>
'''


def main():
    recs, entries = load()
    s = compute(recs, entries)
    f = build_fragments(recs, entries, s)
    cur = s['cur']
    t = HTML_TMPL
    reps = {
        '__CSS__': CSS,
        '__JS__': JS,
        '__JS_DATA__': f['js_data'],
        '__GENERATED_AT__': f['generated_at'],
        '__TICKET_BALLS__': f['ticket_balls'],
        '__TICKET_AT__': cur.get('generated_at', '').replace('T', ' '),
        '__CUR_ISSUE__': cur['issue'],
        '__CUR_DATE__': cur['date'],
        '__CUR_WDAY__': wday_cn(cur['date']),
        '__LEDGER_STATS__': f['ledger_stats'],
        '__LEDGER_ROWS__': f['ledger_rows'],
        '__LG_N__': str(s['lg_n']),
        '__LG_DONE__': str(s['lg_done']),
        '__EV__': '%.2f' % s['ev_per_bet'],
        '__FC_AVG_WAN__': '%.1f' % (s['fc_avg_amount'] / 1e4),
        '__REAL_BLOCK__': f['real_block'],
        '__STAT_CARDS__': f['stat_cards'],
        '__TIER_ROWS__': f['tier_rows'],
        '__CALIB__': f['calib'],
        '__RED_HEAT__': f['red_heat'],
        '__BLUE_HEAT__': f['blue_heat'],
        '__RED_TOP__': f['red_top'],
        '__RED_BOTTOM__': f['red_bottom'],
        '__BLUE_TOP__': f['blue_top'],
        '__BLUE_BOTTOM__': f['blue_bottom'],
        '__DRAW_ROWS__': f['draw_rows'],
        '__BT_CHIPS__': f['bt_chips'],
        '__BT_BEST__': f['bt_best_name'],
        '__N__': str(s['n']),
        '__FIRST_ISSUE__': s['first_issue'],
        '__LAST_ISSUE__': s['last_issue'],
        '__FIRST_DATE__': s['first_date'],
        '__LAST_DATE__': s['last_date'],
        '__ZERO_COUNT__': str(len(s['fc_zero_draws'])),
        '__ZERO_LIST__': '、'.join(s['fc_zero_draws']) if s['fc_zero_draws'] else '',
        '__COMBOS_ANY__': fmt_int(s['combos_any']),
        '__INV_ANY__': '%.2f' % (1 / s['p_any']),
        '__P_ANY__': '%.3f' % (s['p_any'] * 100),
        '__RTP__': '%.1f' % (s['rtp'] * 100),
        '__SALES_YI__': '%.2f' % (s['sales_total'] / 1e8),
        '__BETS_YI__': '%.1f' % (s['bets_total'] / 1e8),
        '__EXP_FIRST__': '{:,.1f}'.format(s['exp_first']),
        '__EXP_SECOND__': '{:,.1f}'.format(s['exp_second']),
        '__FC_TOTAL__': fmt_int(s['fc_total']),
        '__SC_TOTAL__': fmt_int(s['sc_total']),
        '__BT_DRAWS__': str(s['bt_draws']),
        '__BT_COST__': fmt_int(s['bt_cost']),
        '__BT_HITS__': str(len(s['bt'])),
        '__BT_EXP_HITS__': '%.1f' % s['bt_exp_hits'],
        '__BT_WON__': fmt_int(s['bt_won']),
        '__BT_ROI__': '%.1f' % (s['bt_roi'] * 100),
        '__BT_EXP_ROI__': '%.1f' % (s['ev_per_bet'] / 2 * 100),
        '__RED_EXP__': '%.1f' % s['red_exp'],
        '__BLUE_EXP__': '%.2f' % s['blue_exp'],
    }
    for k, v in reps.items():
        t = t.replace(k, v)
    open(OUT, 'w', encoding='utf-8').write(t)
    print('OK 生成 %s（%d 字节）· %d 期 · 挑战票 %s | 回测 %d 次中奖 ¥%d' % (
        OUT, len(t), s['n'], cur['reds'] + [cur['blue']], len(s['bt']), s['bt_won']))
    return OUT


if __name__ == '__main__':
    main()
