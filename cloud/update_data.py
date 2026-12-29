#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
双色球数据更新 pipeline（定期运行，刷新"双色球模拟器.html"内嵌数据）。

流程：抓取 500彩票网历史开奖 -> 解析 -> 按"最近 1 年"滚动窗口统计
（红球/蓝球频次、概率、期望、当前遗漏、浮动奖官方均值）-> 写出 data/ssq_data.json
（兜底文件）-> 调用 build_ssq.build_html 重新生成 HTML。

任何环节失败都会回退到已有的 data/ssq_data.json，保证页面不崩。
"""
import re, json, datetime, sys, os, time, subprocess
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_JSON = os.path.join(BASE, 'data', 'ssq_data.json')
HTML_OUT = os.path.join(BASE, '双色球模拟器.html')

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'


def build_url():
    """按期号动态构造抓取范围：覆盖前 3 年到明年底，确保永远能取到最新一期，
    不必随年份手工改 start/end。双色球期号格式为 YYNNN（如 26121 = 2026 年第 121 期）。"""
    y = datetime.date.today().year
    yy = y % 100
    start = (yy - 3) * 1000 + 1
    end = (yy + 1) * 1000 + 400
    return 'https://datachart.500.com/ssq/history/newinc/history.php?start=%d&end=%d' % (start, end)


def fetch_html():
    """优先用 curl（有总时长上限，实测数秒完成）；失败再回退 urllib 重试。
    500.com 的分块响应偶发 IncompleteRead（urllib 可能卡十几分钟），故加此兜底。"""
    url = build_url()
    try:
        cp = subprocess.run(['curl', '-sS', '--max-time', '90', '-A', UA, url],
                            capture_output=True, timeout=120)
        if cp.returncode == 0 and len(cp.stdout) > 5000:
            return cp.stdout.decode('utf-8', errors='replace')
    except Exception:
        pass
    last = None
    for _ in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=40) as resp:
                return resp.read().decode('utf-8', errors='replace')
        except Exception as e:
            last = e
            time.sleep(2)
    raise last


def parse(html):
    html = re.sub(r'<!--.*?-->', '', html, flags=re.S)
    rows = re.findall(r'<tr class="t_tr1">(.*?)</tr>', html, re.S)
    records = []
    for row in rows:
        cells = re.findall(r'<td[^>]*>(.*?)</td>', row, re.S)
        vals = [re.sub(r'<[^>]+>', '', c).strip().replace('&nbsp;', '').strip() for c in cells]
        issue = ''
        balls = []
        misc = []
        for v in vals:
            if not issue and re.fullmatch(r'\d{5}', v):
                issue = v
            elif len(balls) < 7 and re.fullmatch(r'\d{1,2}', v):
                balls.append(int(v))
            else:
                misc.append(v)
        if not issue or len(balls) != 7:
            continue
        reds, blue = balls[:6], balls[6]
        if any(x < 1 or x > 33 for x in reds) or blue < 1 or blue > 16:
            continue
        date_cell = next((v for v in misc if re.fullmatch(r'\d{4}-\d{2}-\d{2}', v)), '')
        if not date_cell:
            continue
        num_misc = [int(v.replace(',', '')) for v in misc if re.fullmatch(r'[\d,]+', v) and v]
        keys = ['prize_pool', 'first_prize_count', 'first_prize_amount',
                'second_prize_count', 'second_prize_amount', 'sales']
        rec = {'issue': issue, 'reds': reds, 'blue': blue, 'date': date_cell}
        for i, k in enumerate(keys):
            rec[k] = num_misc[i] if i < len(num_misc) else None
        records.append(rec)
    return records


def omission_map(draws, pool, key):
    # draws: 升序；遗漏 = 从最新一期往前数，连续未出现的期数（出现则计为0）
    latest_first = list(reversed(draws))
    res = {}
    for num in pool:
        cnt = 0
        for d in latest_first:
            hit = (num in d[key]) if isinstance(d[key], list) else (d[key] == num)
            if hit:
                break
            cnt += 1
        res[num] = cnt
    return res


# 始终保留最近 N 期（按开奖期号，而非日历日期）；可通过环境变量 SSQ_KEEP_PERIODS 调整（默认 150）
try:
    KEEP_PERIODS = int(os.environ.get('SSQ_KEEP_PERIODS', '150'))
except ValueError:
    KEEP_PERIODS = 150


def compute(records, keep=KEEP_PERIODS):
    # 按开奖期号升序，取最近 keep 期 —— 即"按双色球开奖期数"滚动统计
    records.sort(key=lambda r: int(r['issue']))
    ly = records[-keep:]
    if not ly:
        raise ValueError('无有效数据，可能抓取失败或页面结构变化')
    n = len(ly)

    from collections import Counter
    red_counter = Counter()
    blue_counter = Counter()
    for r in ly:
        red_counter.update(r['reds'])
        blue_counter.update([r['blue']])

    red_freq = {i: red_counter.get(i, 0) for i in range(1, 34)}
    blue_freq = {i: blue_counter.get(i, 0) for i in range(1, 17)}
    red_prob = {i: round(red_freq[i] / n, 4) for i in range(1, 34)}
    blue_prob = {i: round(blue_freq[i] / n, 4) for i in range(1, 17)}
    red_exp = round(n * 6 / 33, 2)
    blue_exp = round(n * 1 / 16, 2)

    def avg(lst):
        lst = [x for x in lst if x is not None]
        return round(sum(lst) / len(lst)) if lst else 0

    fp = avg([r['first_prize_amount'] for r in ly])
    sp = avg([r['second_prize_amount'] for r in ly])
    fc = avg([r['first_prize_count'] for r in ly])
    sc = avg([r['second_prize_count'] for r in ly])
    pool_avg = avg([r['prize_pool'] for r in ly])
    pool_latest = next((r['prize_pool'] for r in reversed(ly) if r['prize_pool']), 0)

    red_omission = omission_map(ly, range(1, 34), 'reds')
    blue_omission = omission_map(ly, range(1, 17), 'blue')

    embed = {
        'meta': {
            'source': '500彩票网 双色球历史开奖',
            'period_start': ly[0]['date'],
            'period_end': ly[-1]['date'],
            'draws': n,
            'generated_at': datetime.date.today().isoformat(),
        },
        'red_freq': red_freq,
        'blue_freq': blue_freq,
        'red_prob': red_prob,
        'blue_prob': blue_prob,
        'red_expected': red_exp,
        'blue_expected': blue_exp,
        'red_omission': red_omission,
        'blue_omission': blue_omission,
        'stats': {
            'ly_count': n,
            'first_prize_avg_amount': fp,
            'second_prize_avg_amount': sp,
            'first_prize_avg_count': fc,
            'second_prize_avg_count': sc,
            'prize_pool_avg': pool_avg,
            'prize_pool_latest': pool_latest,
        },
        'recent': [
            {'issue': r['issue'], 'date': r['date'], 'reds': r['reds'], 'blue': r['blue']}
            for r in ly[-30:]
        ],
        'draws': [
            {'issue': r['issue'], 'date': r['date'], 'reds': r['reds'], 'blue': r['blue']}
            for r in ly
        ],
    }
    return embed


def main():
    sys.path.insert(0, BASE)
    from build_ssq import build_html

    os.makedirs(os.path.dirname(DATA_JSON), exist_ok=True)

    try:
        html = fetch_html()
        records = parse(html)
        if len(records) < 50:
            raise ValueError('抓取记录过少（%d），疑似页面结构变化' % len(records))

        # 按开奖期数自动更新：若线上最新期号未超过本地已有数据，则跳过重写
        latest_online = max(int(r['issue']) for r in records)
        prev_latest = None
        if os.path.exists(DATA_JSON):
            try:
                prev = json.load(open(DATA_JSON, encoding='utf-8'))
                prev_latest = max(int(d['issue']) for d in prev.get('draws', [])) if prev.get('draws') else None
            except Exception:
                prev_latest = None
        if prev_latest is not None and latest_online <= prev_latest:
            print('INFO 线上最新期 %d 未超过本地 %d，无新开奖期，跳过更新。' % (latest_online, prev_latest))
            return

        embed = compute(records)
        # 先写出兜底数据
        json.dump(embed, open(DATA_JSON, 'w', encoding='utf-8'), ensure_ascii=False)
        out = build_html(embed)
        open(HTML_OUT, 'w', encoding='utf-8').write(out)
        print('OK 更新成功：%d 期（%s ~ %s），生成时间 %s，HTML %d 字节'
              % (embed['meta']['draws'], embed['meta']['period_start'],
                 embed['meta']['period_end'], embed['meta']['generated_at'], len(out)))
    except Exception as e:
        # 回退：若已有兜底数据，则用它重新生成 HTML，保证页面可用
        if os.path.exists(DATA_JSON):
            embed = json.load(open(DATA_JSON, encoding='utf-8'))
            out = build_html(embed)
            open(HTML_OUT, 'w', encoding='utf-8').write(out)
            print('WARN 抓取/解析失败（%s），已回退到上次成功数据（%s）重新生成 HTML'
                  % (e, embed['meta']['generated_at']))
        else:
            print('ERROR 首次运行且抓取失败（%s），无兜底数据可用。' % e)
            raise


if __name__ == '__main__':
    main()
