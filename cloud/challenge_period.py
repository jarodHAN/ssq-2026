#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""双色球「每期一注挑战」周期脚本。

用法（在项目目录下）：
  python3 challenge_period.py cycle    # 联网：核验已开奖期 + 生成下一期挑战票 + 刷新报告
  python3 challenge_period.py ensure   # 离线：开奖前兜底，若下一期尚无票则生成（不改已有票）

规则：
  - 每个期号只在开奖前生成 1 注（secrets 密码学随机：33 选 6 不放回 + 16 选 1），生成后固定不变；
  - 挑战票账本：data/challenge_ledger.json；结果只以官方开奖为准；
  - 已核验的期次永不重算；已有期号不会重复出票（幂等，可安全多次运行）。
"""
import datetime
import json
import os
import secrets
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import update_data as u  # noqa: E402
import build_report_2026 as br  # noqa: E402
import learn_lab as lab  # noqa: E402

DATA_DIR = os.path.join(BASE, 'data')
LEDGER = os.path.join(DATA_DIR, 'challenge_ledger.json')
LEGACY_TICKET = os.path.join(DATA_DIR, 'challenge_26149.json')
LEGACY_RESULT = os.path.join(DATA_DIR, 'result_26149.json')
RAW = os.path.join(DATA_DIR, 'raw_2026.json')
LIVE_DRAWS = os.path.join(DATA_DIR, 'live_draws.json')
LIVE_START = '2027-01-01'

# 双色球开奖日：周二(1)、周四(3)、周日(6)，weekday 以周一为 0
DRAW_WEEKDAYS = (1, 3, 6)
WDAY_CN = '一二三四五六日'
METHOD = ('secrets.SystemRandom: 6 reds sampled without replacement from 1-33, '
          '1 blue from 1-16 (uniform, pre-draw, fixed)')


def wday_cn(date_iso):
    return '周' + WDAY_CN[datetime.date.fromisoformat(date_iso).weekday()]


def _now_iso():
    return datetime.datetime.now().strftime('%Y-%m-%dT%H:%M:%S')


def _now_str():
    return datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def _load_json(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def _save_json(path, obj):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


# ---------------------------------------------------------------- ledger

def migrate_ledger():
    """首次运行：把一次性挑战（26149）迁移为账本第一条记录。"""
    entries = []
    if os.path.exists(LEGACY_TICKET):
        tk = _load_json(LEGACY_TICKET)
        entry = {
            'issue': tk['target_issue'],
            'date': tk.get('target_date', ''),
            'reds': sorted(tk['reds']),
            'blue': tk['blue'],
            'generated_at': tk.get('generated_at', ''),
            'method': tk.get('method', ''),
            'result': None,
        }
        if os.path.exists(LEGACY_RESULT):
            rs = _load_json(LEGACY_RESULT)
            entry['result'] = {
                'reds': rs['reds'],
                'blue': rs['blue'],
                'hit_reds': len(set(entry['reds']) & set(rs['reds'])),
                'hit_blue': entry['blue'] == rs['blue'],
                'tier': rs.get('tier', 0),
                'tier_name': rs.get('tier_name', ''),
                'prize': rs.get('prize', 0),
                'checked_at': rs.get('checked_at', ''),
            }
        entries.append(entry)
    return {'version': 1, 'entries': entries}


def load_ledger():
    if os.path.exists(LEDGER):
        led = _load_json(LEDGER)
        led.setdefault('entries', [])
        return led
    led = migrate_ledger()
    _save_json(LEDGER, led)
    return led


def save_ledger(led):
    led['entries'].sort(key=lambda e: int(e['issue']))
    _save_json(LEDGER, led)


# ---------------------------------------------------------------- planning

def next_draw_date(after_date_iso):
    """给定上一期开奖日，返回下一个开奖日（周二/周四/周日）。"""
    d = datetime.date.fromisoformat(after_date_iso)
    for _ in range(8):
        d += datetime.timedelta(days=1)
        if d.weekday() in DRAW_WEEKDAYS:
            return d.isoformat()
    raise ValueError('无法推算下一个开奖日')


def next_issue_after(latest_issue, next_date_iso):
    """年内心期号 +1；跨年首期按 YY001 起编（与历史规律一致：2024/2025 均为 001 起）。"""
    yy = '%02d' % (datetime.date.fromisoformat(next_date_iso).year % 100)
    if latest_issue[:2] == yy:
        return str(int(latest_issue) + 1)
    return yy + '001'


def gen_ticket():
    reds = sorted(secrets.SystemRandom().sample(range(1, 34), 6))
    blue = secrets.randbelow(16) + 1
    return reds, blue


def plan_next(led, latest_issue, latest_date):
    """为 latest_issue 的下一期出票；已存在则不动。返回新 entry 或 None。"""
    next_date = next_draw_date(latest_date)
    issue = next_issue_after(latest_issue, next_date)
    if any(e['issue'] == issue for e in led['entries']):
        return None
    reds, blue = gen_ticket()
    entry = {
        'issue': issue,
        'date': next_date,
        'reds': reds,
        'blue': blue,
        'generated_at': _now_iso(),
        'method': METHOD,
        'result': None,
    }
    led['entries'].append(entry)
    return entry


# ---------------------------------------------------------------- verify

def verify_pending(led, recs_by_issue):
    """对尚未核验、且官方已开奖的期次写入结果。返回本次新核验的 entry 列表。"""
    done = []
    for e in led['entries']:
        if e.get('result'):
            continue
        rec = recs_by_issue.get(e['issue'])
        if not rec:
            continue
        hit_reds = len(set(e['reds']) & set(rec['reds']))
        hit_blue = (e['blue'] == rec['blue'])
        tier = br.tier_of(e['reds'], e['blue'], rec['reds'], rec['blue'])
        if tier == 1:
            prize = rec.get('first_prize_amount') or 0
        elif tier == 2:
            prize = rec.get('second_prize_amount') or 0
        else:
            prize = br.FIXED.get(tier, 0)
        tier_name = ('%s等奖' % '一二三四五六'[tier - 1]) if tier else '未中奖'
        e['date'] = rec['date']  # 以官方实际开奖日为准（休市等情况下预计日可能偏差）
        e['result'] = {
            'reds': rec['reds'],
            'blue': rec['blue'],
            'hit_reds': hit_reds,
            'hit_blue': hit_blue,
            'tier': tier,
            'tier_name': tier_name,
            'prize': prize,
            'checked_at': _now_str(),
        }
        done.append(e)
    return done


def _fmt_ticket(e):
    return '红 %s + 蓝 %02d' % (' '.join('%02d' % x for x in e['reds']), e['blue'])


def print_result(e):
    r = e['result']
    print('RESULT 第 %s 期（%s %s）开奖：红 %s + 蓝 %02d；挑战票 %s → %s%s' % (
        e['issue'], e['date'], wday_cn(e['date']),
        ' '.join('%02d' % x for x in r['reds']), r['blue'],
        _fmt_ticket(e), r['tier_name'],
        ('  ¥%s' % format(int(r['prize']), ',')) if r.get('prize') else ''))


def print_plan(e):
    print('PLAN 第 %s 期（%s %s）挑战票：%s（开奖前生成，固定不变）' % (
        e['issue'], e['date'], wday_cn(e['date']), _fmt_ticket(e)))


def print_summary(led):
    done = [e for e in led['entries'] if e.get('result')]
    cost = 2 * len(done)
    won = sum((e['result'].get('prize') or 0) for e in done)
    hits = sum(1 for e in done if (e['result'].get('tier') or 0) > 0)
    best = min((e['result']['tier'] for e in done if e['result'].get('tier')), default=0)
    print('SUMMARY 账本 %d 期（已核验 %d 期）：成本 ¥%d · 中奖 %d 次 · 累计奖金 ¥%s · 最高 %s' % (
        len(led['entries']), len(done), cost, hits, format(int(won), ','),
        ('%s等奖' % '一二三四五六'[best - 1]) if best else '未中奖'))


# ---------------------------------------------------------------- commands

def cycle():
    led = load_ledger()
    try:
        html = u.fetch_html()
        recs = u.parse(html)
    except Exception as e:
        print('ERROR 抓取/解析开奖数据失败：%s（账本与报告未改动）' % e)
        return 1
    if len(recs) < 50:
        print('ERROR 抓取记录过少（%d），可能页面结构变化（未改动账本）' % len(recs))
        return 1

    # 同步 2026 年度原始数据（年度报告统计口径仍为 2026 年）
    recs26 = sorted((r for r in recs if str(r.get('date', '')).startswith('2026')),
                    key=lambda r: int(r['issue']))
    if len(recs26) >= 100:
        _save_json(RAW, recs26)
    # 同步 2027 起的实盘开奖（含一二等奖单注奖金），供学习实验评分使用
    live = sorted((r for r in recs if str(r.get('date', '')) >= LIVE_START),
                  key=lambda r: int(r['issue']))
    if live:
        _save_json(LIVE_DRAWS, live)

    by_issue = {r['issue']: r for r in recs}
    done = verify_pending(led, by_issue)
    for e in done:
        print_result(e)

    # 以官方已开奖的最新一期为基准，为下一期出票
    latest = max(recs, key=lambda r: int(r['issue']))
    new_entry = plan_next(led, latest['issue'], latest['date'])
    if new_entry:
        print_plan(new_entry)

    save_ledger(led)
    br.main()
    print_summary(led)
    try:
        learn_log = lab.sync()
        lab.print_summary(learn_log)
    except Exception as e:  # 学习实验不应影响主流程
        print('WARN 学习实验同步失败：%s' % e)

    pending = [e for e in led['entries'] if not e.get('result')]
    for e in pending:
        print('PENDING 第 %s 期（%s %s）尚待官方开奖公布。' % (e['issue'], e['date'], wday_cn(e['date'])))
    return 0


def ensure():
    """离线兜底：确保「最新一期」若是开奖日当天运行、挑战票已提前生成。"""
    led = load_ledger()
    done = [e for e in led['entries'] if e.get('result')]
    if not done:
        print('INFO 账本中没有已核验期次，请先运行 cycle。')
        return 0
    # 用账本里最新一期（已核验）作为基准
    last_done = max(done, key=lambda e: int(e['issue']))
    new_entry = plan_next(led, last_done['issue'], last_done['date'])
    if new_entry:
        save_ledger(led)
        print_plan(new_entry)
        br.main()
        try:
            learn_log = lab.sync()
            lab.print_summary(learn_log)
        except Exception as e:
            print('WARN 学习实验同步失败：%s' % e)
    else:
        pending = [e for e in led['entries'] if not e.get('result')]
        for e in pending:
            print('INFO 第 %s 期（%s %s）挑战票已就绪：%s' % (
                e['issue'], e['date'], wday_cn(e['date']), _fmt_ticket(e)))
        if not pending:
            print('INFO 无待开奖期次。')
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    cmd = argv[0] if argv else 'cycle'
    if cmd == 'cycle':
        return cycle()
    if cmd == 'ensure':
        return ensure()
    print('用法：python3 challenge_period.py [cycle|ensure]')
    return 2


if __name__ == '__main__':
    sys.exit(main())
