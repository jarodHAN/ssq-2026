import sys, json

TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>双色球模拟器 · 完整规则版</title>
<style>
  :root{
    --bg:#0e1020; --panel:#171a33; --panel2:#1f2347; --line:#2c315c;
    --txt:#e9ecff; --sub:#9aa3d4; --red:#ff4d5e; --blue:#2f8bff;
    --gold:#ffce4d; --green:#39d98a; --dim:#6b73a8;
  }
  *{box-sizing:border-box;margin:0;padding:0}
  body{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;
    background:radial-gradient(1200px 600px at 70% -10%,#1b1f44 0%,var(--bg) 60%);color:var(--txt);
    min-height:100vh;line-height:1.5;padding-bottom:40px}
  header{padding:22px 24px 14px;border-bottom:1px solid var(--line);
    background:linear-gradient(90deg,#1a0e16,#171a33)}
  header h1{font-size:22px;letter-spacing:1px}
  header h1 .dot{color:var(--red)}
  header p{color:var(--sub);font-size:13px;margin-top:4px}
  .wrap{max-width:1080px;margin:0 auto;padding:0 16px}
  nav{display:flex;gap:8px;margin:18px 0;flex-wrap:wrap}
  nav button{background:var(--panel);border:1px solid var(--line);color:var(--sub);
    padding:9px 16px;border-radius:10px;cursor:pointer;font-size:14px;transition:.15s}
  nav button.active{background:var(--red);color:#fff;border-color:var(--red);font-weight:600}
  nav button:hover{border-color:var(--red);color:var(--txt)}
  section{display:none}
  section.active{display:block;animation:fade .25s ease}
  @keyframes fade{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
  .card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:18px;margin-bottom:16px}
  .card h3{font-size:15px;margin-bottom:12px;color:var(--gold);letter-spacing:.5px}
  .stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:10px}
  .stat{background:var(--panel2);border:1px solid var(--line);border-radius:10px;padding:12px;text-align:center}
  .stat .v{font-size:20px;font-weight:700}
  .stat .l{font-size:12px;color:var(--sub);margin-top:2px}
  .stat .v.green{color:var(--green)} .stat .v.red{color:var(--red)} .stat .v.gold{color:var(--gold)}
  .balls-label{display:flex;justify-content:space-between;align-items:center;margin:14px 0 8px;font-size:14px}
  .balls-label .need{color:var(--sub);font-size:13px}
  .grid{display:flex;flex-wrap:wrap;gap:8px}
  .ball{width:42px;height:42px;border-radius:50%;display:flex;align-items:center;justify-content:center;
    font-size:15px;font-weight:600;cursor:pointer;border:2px solid var(--line);background:var(--panel2);
    color:var(--txt);user-select:none;transition:.12s}
  .ball.red:hover{border-color:var(--red)}
  .ball.blue:hover{border-color:var(--blue)}
  .ball.red.sel{background:var(--red);border-color:var(--red);color:#fff;box-shadow:0 0 0 3px rgba(255,77,94,.25)}
  .ball.blue.sel{background:var(--blue);border-color:var(--blue);color:#fff;box-shadow:0 0 0 3px rgba(47,139,255,.25)}
  .ball.blue{color:#bcd6ff}
  .actions{display:flex;gap:10px;flex-wrap:wrap;margin-top:14px;align-items:center}
  .btn{background:var(--panel2);border:1px solid var(--line);color:var(--txt);padding:9px 14px;
    border-radius:9px;cursor:pointer;font-size:14px;transition:.15s}
  .btn:hover{border-color:var(--red)}
  .btn.primary{background:var(--red);border-color:var(--red);color:#fff;font-weight:700;font-size:15px;padding:11px 26px}
  .btn.primary:hover{filter:brightness(1.1)}
  .btn:disabled{opacity:.4;cursor:not-allowed}
  .mult{display:flex;align-items:center;gap:8px}
  .mult button{width:34px;height:34px;border-radius:8px;border:1px solid var(--line);background:var(--panel2);color:var(--txt);cursor:pointer;font-size:16px}
  .mult .m{font-size:18px;font-weight:700;min-width:34px;text-align:center;color:var(--gold)}
  .stake{font-size:14px;color:var(--sub)} .stake b{color:var(--gold);font-size:16px}
  .toggle{display:inline-flex;border:1px solid var(--line);border-radius:9px;overflow:hidden;flex-wrap:wrap}
  .toggle button{background:var(--panel2);border:none;color:var(--sub);padding:8px 14px;cursor:pointer;font-size:13px}
  .toggle button.on{background:var(--blue);color:#fff}
  .result{margin-top:16px;padding:16px;border-radius:12px;border:1px solid var(--line);background:var(--panel2);display:none}
  .result.show{display:block;animation:fade .3s}
  .result .row{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin:8px 0}
  .result .row .k{color:var(--sub);font-size:13px;min-width:64px}
  .win-num{width:38px;height:38px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-weight:700;border:2px solid}
  .win-num.r{border-color:var(--red);color:var(--red);background:rgba(255,77,94,.08)}
  .win-num.b{border-color:var(--blue);color:#7db4ff;background:rgba(47,139,255,.08)}
  .my-num{width:38px;height:38px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-weight:700;border:2px solid var(--line);color:var(--dim)}
  .my-num.r.hit{border-color:var(--green);color:var(--green);background:rgba(57,217,138,.12)}
  .my-num.b.hit{border-color:var(--green);color:var(--green);background:rgba(57,217,138,.12)}
  .prize-tag{font-size:22px;font-weight:800;padding:6px 16px;border-radius:10px;display:inline-block}
  .prize-tag.win{background:rgba(57,217,138,.15);color:var(--green);border:1px solid var(--green)}
  .prize-tag.lose{background:rgba(255,77,94,.12);color:var(--red);border:1px solid var(--red)}
  .prize-tag.float{background:rgba(255,206,77,.15);color:var(--gold);border:1px solid var(--gold)}
  .hist{max-height:320px;overflow:auto;margin-top:6px}
  .hist table{width:100%;border-collapse:collapse;font-size:13px}
  .hist th,.hist td{padding:8px 6px;text-align:center;border-bottom:1px solid var(--line)}
  .hist th{color:var(--sub);font-weight:600;position:sticky;top:0;background:var(--panel)}
  .hist .mini{display:inline-block;width:20px;height:20px;line-height:20px;border-radius:50%;font-size:11px;margin:0 1px}
  .hist .mini.r{background:rgba(255,77,94,.18);color:#ff9aa5}
  .hist .mini.b{background:rgba(47,139,255,.18);color:#9cc4ff}
  .hist .amt{font-weight:700} .hist .amt.p{color:var(--green)} .hist .amt.z{color:var(--sub)}
  .freqbar{display:flex;align-items:flex-end;gap:3px;height:150px;padding:10px 4px 0;overflow-x:auto;border-bottom:1px solid var(--line)}
  .freqbar .col{flex:0 0 auto;width:14px;display:flex;flex-direction:column;justify-content:flex-end;align-items:center}
  .freqbar .col .bar{width:100%;border-radius:3px 3px 0 0;min-height:2px}
  .freqbar .col .lab{font-size:9px;color:var(--sub);margin-top:3px}
  .legend{font-size:12px;color:var(--sub);margin:10px 0;display:flex;gap:14px;flex-wrap:wrap;align-items:center}
  .legend i{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:4px;vertical-align:middle}
  table.tbl{width:100%;border-collapse:collapse;font-size:13px;margin-top:8px}
  table.tbl th,table.tbl td{padding:7px 8px;border-bottom:1px solid var(--line);text-align:center}
  table.tbl th{color:var(--sub)}
  table.tbl td.hot{color:var(--red);font-weight:700} table.tbl td.cold{color:var(--blue);font-weight:700}
  .rules p,.rules li{color:var(--sub);font-size:14px;margin:6px 0}
  .rules h4{color:var(--gold);margin:14px 0 6px;font-size:14px}
  table.prize{width:100%;border-collapse:collapse;font-size:13px;margin:8px 0}
  table.prize th,table.prize td{padding:8px 10px;border:1px solid var(--line);text-align:left}
  table.prize th{background:var(--panel2);color:var(--txt)}
  table.prize td.amt{color:var(--gold);font-weight:700;text-align:right;white-space:nowrap}
  .warn{background:rgba(255,206,77,.1);border:1px solid rgba(255,206,77,.4);color:#ffe08a;
    padding:12px 14px;border-radius:10px;font-size:13px;margin:10px 0;line-height:1.6}
  .floatcfg{display:flex;gap:14px;flex-wrap:wrap;align-items:center;margin-top:10px;font-size:13px;color:var(--sub)}
  .floatcfg input{width:120px;background:var(--panel2);border:1px solid var(--line);color:var(--txt);
    border-radius:8px;padding:7px 9px;font-size:13px}
  details summary{cursor:pointer;color:var(--sub);font-size:13px;margin-top:8px}
  .pill{font-size:11px;padding:2px 8px;border-radius:20px;border:1px solid var(--line);color:var(--sub)}
  .footer{color:var(--dim);font-size:12px;text-align:center;margin-top:26px;line-height:1.8}
  .footer b{color:var(--sub)}
</style>
</head>
<body>
<header>
  <div class="wrap">
    <h1><span class="dot">●</span> 双色球模拟器 <span class="pill">完整规则版</span></h1>
    <p id="hd-sub"></p>
  </div>
</header>
<div class="wrap">
  <nav>
    <button class="active" data-tab="game">模拟开奖</button>
    <button data-tab="freq">号码频率 / 概率</button>
    <button data-tab="rules">官方规则与赔率</button>
  </nav>

  <!-- ========== GAME ========== -->
  <section id="game" class="active">
    <div class="card">
      <h3>账户与战绩（模拟彩金，非真实货币）</h3>
      <div class="stats">
        <div class="stat"><div class="v gold" id="s-bal">¥0</div><div class="l">可用彩金</div></div>
        <div class="stat"><div class="v" id="s-bet">¥0</div><div class="l">累计投入</div></div>
        <div class="stat"><div class="v green" id="s-win">¥0</div><div class="l">累计奖金</div></div>
        <div class="stat"><div class="v" id="s-net">¥0</div><div class="l">净收益</div></div>
        <div class="stat"><div class="v" id="s-rounds">0</div><div class="l">参与期数</div></div>
        <div class="stat"><div class="v green" id="s-hits">0</div><div class="l">中奖次数</div></div>
      </div>
      <div class="actions">
        <button class="btn" id="reset">重置账户(¥10000)</button>
      </div>
    </div>

    <div class="card">
      <h3>第一步：选择号码（红球 1–33 至少 6 个、蓝球 1–16 至少 1 个；多选即<b>复式投注</b>，自动拆分多注）</h3>
      <div class="balls-label"><span>红球区（复式：选得越多注数越多）</span><span class="need">已选 <b id="rc">0</b>/33</span></div>
      <div class="grid" id="redGrid"></div>
      <div class="balls-label"><span>蓝球区（复式：可选多个蓝球）</span><span class="need">已选 <b id="bc">0</b>/16</span></div>
      <div class="grid" id="blueGrid"></div>
      <div class="actions">
        <button class="btn" id="rand">🎲 机选一注</button>
        <button class="btn" id="clear">清空</button>
      </div>
    </div>

    <!-- ===== 预测下一期（选号参考） ===== -->
    <div class="card">
      <h3>智能选号参考（"预测下一期" · 仅供娱乐）</h3>
      <div class="actions">
        <span class="stake">策略</span>
        <div class="toggle" id="predToggle">
          <button class="on" data-mode="random">随机</button>
          <button data-mode="hot">热号优先</button>
          <button data-mode="cold">冷号优先</button>
          <button data-mode="omission">遗漏优先</button>
          <button data-mode="balanced">均衡</button>
        </div>
      </div>
      <div class="actions">
        <button class="btn primary" id="predict">🎲 生成参考号码并填入</button>
      </div>
      <div class="warn" id="predictNote" style="display:none"></div>
      <p class="rules" style="font-size:13px;color:var(--sub);margin-top:4px">
        <b>重要说明：</b>所谓"预测"并不具备真实预测能力。双色球每期开奖为<b>独立随机</b>事件，过去号码的频率、冷热、遗漏<b>均不影响</b>下一期结果。"冷号优先 / 遗漏优先"所依据的"冷号回补"是典型<b>赌徒谬误</b>。以下策略仅按历史统计加权随机抽样，作为选号娱乐参考，<b>切勿据此真实投注</b>。
      </p>
    </div>

    <div class="card">
      <h3>第二步：倍投（加倍）与开奖设置</h3>
      <div class="actions">
        <div class="mult">
          <span class="stake">倍数(加倍)</span>
          <button id="mminus">−</button>
          <span class="m" id="mval">1</span>
          <button id="mplus">＋</button>
        </div>
        <span class="stake">生成注数：<b id="zz">0</b> 注</span>
        <span class="stake">总投注：<b id="stake">¥0</b>（注数 × ¥2 × 倍数）</span>
      </div>
      <div class="warn" id="zzwarn" style="display:none"></div>
      <div class="actions">
        <span class="stake">中奖号码来源</span>
        <div class="toggle" id="srcToggle">
          <button class="on" data-src="random">随机模拟开奖</button>
          <button data-src="real">调取真实历史期</button>
        </div>
      </div>
      <details>
        <summary>浮动奖（一/二等奖）单注奖金设置 — 默认取自真实近期官方均值，可手动调整</summary>
        <div class="floatcfg">
          <label>一等奖单注：¥<input id="f1" type="number" min="0" step="100000"></label>
          <label>二等奖单注：¥<input id="f2" type="number" min="0" step="10000"></label>
          <span class="pill" id="floatnote"></span>
        </div>
      </details>
      <div class="actions">
        <button class="btn primary" id="draw">🎯 开始开奖</button>
      </div>
    </div>

    <div class="card result" id="result"></div>

    <div class="card" id="realCard" style="display:none">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
        <h3 style="margin-bottom:0">真实历史期开奖一览（共 <span id="realCount"></span> 期 · 按时间倒序）</h3>
        <span class="stake">点击「🎯 开始开奖」将<b>逐期检索全部期次</b>，列出你的号码在哪些期中奖（不再随机抽期）</span>
      </div>
      <div class="legend" id="realLegend" style="display:none"><span class="hl">🔶 高亮行</span> = 你这组号码在该期中奖（检索后显示）</div>
      <div class="hist"><table id="realTbl">
        <thead><tr><th>期号</th><th>开奖日期</th><th>红球</th><th>蓝球</th></tr></thead>
        <tbody id="realBody"></tbody>
      </table></div>
    </div>

    <div class="card">
      <div style="display:flex;justify-content:space-between;align-items:center">
        <h3 style="margin-bottom:0">我的开奖记录</h3>
        <button class="btn" id="clearHist">清空记录</button>
      </div>
      <div class="hist"><table id="histTbl">
        <thead><tr><th>期序</th><th>我的号码</th><th>中奖号码</th><th>注数×倍数</th><th>投入</th><th>奖级</th><th>奖金</th></tr></thead>
        <tbody id="histBody"></tbody>
      </table></div>
    </div>
  </section>

  <!-- ========== FREQ ========== -->
  <section id="freq">
    <div class="card">
      <h3>红球 1–33 出现次数分布（统计期 <span id="freqRange"></span>，共 <span id="freqN"></span> 期）</h3>
      <div class="freqbar" id="redBars"></div>
      <div class="legend">
        <span>理论期望每号出现 <b id="redExp"></b> 次</span>
        <span><i style="background:var(--red)"></i>高于期望（偏热）</span>
        <span><i style="background:var(--blue)"></i>低于期望（偏冷）</span>
        <span><i style="background:#5a608f"></i>接近期望</span>
      </div>
      <table class="tbl" id="redTbl"></table>
    </div>
    <div class="card">
      <h3>蓝球 1–16 出现次数分布</h3>
      <div class="freqbar" id="blueBars"></div>
      <div class="legend"><span>理论期望每号出现 <b id="blueExp"></b> 次</span></div>
      <table class="tbl" id="blueTbl"></table>
    </div>
    <div class="warn" id="freqWarn"></div>
  </section>

  <!-- ========== RULES ========== -->
  <section id="rules" class="rules">
    <div class="card">
      <h3>双色球玩法规则（完整模拟）</h3>
      <p>每注由 <b>6 个红球（1–33，不重复）+ 1 个蓝球（1–16）</b> 组成，每注投注金额 <b>¥2</b>。<b>复式投注</b>：红球选超过 6 个、或蓝球选超过 1 个（或两者都超），系统按组合数 C(红球数,6)×蓝球数 自动拆分为多注（例如 7+1=7 注、6+2=2 注、7+2=14 注），各注独立兑奖、奖金累加。<b>倍投（加倍）</b>：同一组选号购买 N 倍，投入与中奖金额均 ×N。</p>
      <h4>奖级与赔率（官方）</h4>
      <table class="prize">
        <thead><tr><th>奖级</th><th>命中条件</th><th>类型</th><th class="amt">单注奖金</th></tr></thead>
        <tbody>
          <tr><td>一等奖</td><td>6 红 + 1 蓝</td><td>浮动</td><td class="amt" id="r-f1"></td></tr>
          <tr><td>二等奖</td><td>6 红 + 0 蓝</td><td>浮动</td><td class="amt" id="r-f2"></td></tr>
          <tr><td>三等奖</td><td>5 红 + 1 蓝</td><td>固定</td><td class="amt">¥3,000</td></tr>
          <tr><td>四等奖</td><td>5 红+0 蓝 或 4 红+1 蓝</td><td>固定</td><td class="amt">¥200</td></tr>
          <tr><td>五等奖</td><td>4 红+0 蓝 或 3 红+1 蓝</td><td>固定</td><td class="amt">¥10</td></tr>
          <tr><td>六等奖</td><td>2 红+1 蓝 或 1 红+1 蓝 或 0 红+1 蓝</td><td>固定</td><td class="amt">¥5</td></tr>
        </tbody>
      </table>
      <p>浮动奖（一/二等奖）按当期奖池与中奖注数分配，单注金额每期浮动；本模拟器默认使用统计期内官方实际均值，可在开奖面板手动调整。</p>
      <h4>官方理论中奖概率</h4>
      <p>总组合数 C(33,6)×16 = 17,721,088 注。各奖级理论概率：</p>
      <table class="prize">
        <thead><tr><th>奖级</th><th>理论概率</th><th>约 1 / 注数</th></tr></thead>
        <tbody id="probBody"></tbody>
      </table>
      <div class="warn">
        ⚠️ 理性购彩提示：彩票每期开奖为<b>独立随机事件</b>。本页"频率/概率"展示的是已开奖号码的历史统计，<b>不代表未来走势</b>——上一期出的号码下一期出现概率不变（赌徒谬误）。任何"热号必出""冷号回补"的说法均无数学依据。本工具仅用于规则体验与娱乐，请勿用于真实投注决策。本页"预测/选号参考"功能同样<b>不能预测</b>未来开奖。
      </div>
    </div>
  </section>

  <div class="footer">
    数据来源：<b>500彩票网</b> 双色球历史开奖 ｜ 统计口径：<b>最近 1 年</b>真实开奖（随开奖日期滚动更新）<br>
    数据生成时间：<b id="genAt"></b> ｜ 本页数据每周一 / 三 / 五自动更新（也可手动运行 <b>update_data.py</b> 刷新）
  </div>
</div>

<script>
const DATA = <<<DATA>>>;
const REDS = 33, BLUES = 16, PRICE = 2;
const F = DATA.stats.first_prize_avg_amount, S = DATA.stats.second_prize_avg_amount;

// ---------- state ----------
let sel = {red:new Set(), blue:new Set()};
let mult = 1;
let srcMode = 'random';
let predMode = 'random';
let floatAmt = {1:F, 2:S};
let bal = 10000, totalBet=0, totalWin=0, rounds=0, hits=0;
let history = [];

// ---------- helpers ----------
const $ = s=>document.querySelector(s);
const fmt = n=>'¥'+Math.round(n).toLocaleString('zh-CN');
function C(n,k){let r=1;for(let i=0;i<k;i++)r=r*(n-i)/(i+1);return r;}

// ---------- header ----------
$('#hd-sub').textContent = `数据来源：${DATA.meta.source} ｜ 统计期 ${DATA.meta.period_start} ~ ${DATA.meta.period_end}（${DATA.meta.draws} 期）｜ 数据生成 ${DATA.meta.generated_at}`;
$('#genAt').textContent = DATA.meta.generated_at;

// ---------- build ball grids ----------
function buildGrids(){
  const rg=$('#redGrid'), bg=$('#blueGrid'); rg.innerHTML=''; bg.innerHTML='';
  for(let i=1;i<=REDS;i++){const b=document.createElement('div');b.className='ball red';b.textContent=i;b.onclick=()=>toggleRed(i,b);rg.appendChild(b);}
  for(let i=1;i<=BLUES;i++){const b=document.createElement('div');b.className='ball blue';b.textContent=i;b.onclick=()=>toggleBlue(i,b);bg.appendChild(b);}
}
function toggleRed(n,el){ if(sel.red.has(n)){sel.red.delete(n);el.classList.remove('sel');} else { if(sel.red.size>=33)return; sel.red.add(n);el.classList.add('sel');} updCounts(); }
function toggleBlue(n,el){ if(sel.blue.has(n)){sel.blue.delete(n);el.classList.remove('sel');} else { if(sel.blue.size>=16)return; sel.blue.add(n);el.classList.add('sel');} updCounts(); }
function updCounts(){ $('#rc').textContent=sel.red.size; $('#bc').textContent=sel.blue.size; updateCombo(); }

function updateCombo(){
  const r=sel.red.size, b=sel.blue.size;
  const z=(r>=6&&b>=1)?C(r,6)*b:0;
  $('#zz').textContent=z.toLocaleString('zh-CN');
  const cost=z*PRICE*mult;
  $('#stake').textContent=fmt(cost);
  const w=$('#zzwarn');
  if(z>5000){w.style.display='block';w.textContent=`⚠️ 复式注数较大（${z.toLocaleString('zh-CN')} 注），单期投注额 ${fmt(cost)}。复式成本随注数快速增长，请量力而行。`;}
  else w.style.display='none';
  return {z,cost};
}

function randomMy(){
  sel.red.clear(); sel.blue.clear();
  const pool=[...Array(33)].map((_,i)=>i+1);
  for(let i=0;i<6;i++){const j=Math.floor(Math.random()*(pool.length));sel.red.add(pool.splice(j,1)[0]);}
  sel.blue.add(Math.floor(Math.random()*16)+1);
  paintSel(); updCounts();
}
function paintSel(){
  document.querySelectorAll('#redGrid .ball').forEach(b=>{b.classList.toggle('sel',sel.red.has(+b.textContent));});
  document.querySelectorAll('#blueGrid .ball').forEach(b=>{b.classList.toggle('sel',sel.blue.has(+b.textContent));});
}
function clearAll(){sel.red.clear();sel.blue.clear();paintSel();updCounts();}

// ---------- multiplier ----------
function setMult(m){mult=Math.max(1,Math.min(50,m));$('#mval').textContent=mult;updateCombo();}
$('#mminus').onclick=()=>setMult(mult-1);
$('#mplus').onclick=()=>setMult(mult+1);

// ---------- prediction (选号参考，非真预测) ----------
function wSample(nums, weights, k){
  const pool = nums.map((n,i)=>({n,w:Math.max(weights[i],1e-6)}));
  const out=[];
  for(let i=0;i<k && pool.length;i++){
    const tot=pool.reduce((s,x)=>s+x.w,0);
    let r=Math.random()*tot, idx=pool.length-1;
    for(let j=0;j<pool.length;j++){ r-=pool[j].w; if(r<=0){idx=j;break;} }
    out.push(pool[idx].n); pool.splice(idx,1);
  }
  return out;
}
function predict(){
  const redN=[...Array(REDS)].map((_,i)=>i+1);
  const blueN=[...Array(BLUES)].map((_,i)=>i+1);
  const rf=DATA.red_freq, bf=DATA.blue_freq, ro=DATA.red_omission, bo=DATA.blue_omission;
  const maxR=Math.max(...redN.map(i=>rf[i])), maxB=Math.max(...blueN.map(i=>bf[i]));
  let reds, blue;
  if(predMode==='random'){
    reds=wSample(redN, redN.map(()=>1), 6);
    blue=wSample(blueN, blueN.map(()=>1), 1)[0];
  } else if(predMode==='hot'){
    reds=wSample(redN, redN.map(i=>rf[i]), 6);
    blue=wSample(blueN, blueN.map(i=>bf[i]), 1)[0];
  } else if(predMode==='cold'){
    reds=wSample(redN, redN.map(i=>maxR-rf[i]+1), 6);
    blue=wSample(blueN, blueN.map(i=>maxB-bf[i]+1), 1)[0];
  } else if(predMode==='omission'){
    reds=wSample(redN, redN.map(i=>ro[i]+1), 6);
    blue=wSample(blueN, blueN.map(i=>bo[i]+1), 1)[0];
  } else { // balanced: 3 个来自热号群(频率前16) + 3 个来自冷号群(频率后17)
    const rankedR=[...redN].sort((a,b)=>rf[b]-rf[a]);   // 按频率降序
    const hotPool=rankedR.slice(0,16), coldPool=rankedR.slice(16);
    const a=wSample(hotPool, hotPool.map(i=>rf[i]), 3);
    const b=wSample(coldPool, coldPool.map(i=>maxR-rf[i]+1), 3);
    reds=a.concat(b);
    blue=wSample(blueN, blueN.map(()=>1), 1)[0];
  }
  sel.red=new Set(reds); sel.blue=new Set([blue]);
  paintSel(); updCounts();
  const names={random:'随机',hot:'热号优先',cold:'冷号优先',omission:'遗漏优先',balanced:'均衡(3热+3冷)'};
  const explains={
    random:'完全等概率随机选取 6 个红球 + 1 个蓝球，不参考任何历史数据，与官方每期开奖的真实随机机制一致。',
    hot:'以最近 1 年各号码的实际开出频次为权重——开出越多的号码越容易被抽中，反映"近期活跃号码"的常识性思路，但历史热号并不代表未来更可能开出。',
    cold:'以"理论期望 − 实际开出频次"为反向权重——近期开得越少的号码越容易被抽中，属于"冷号回补"思路，但同样不具备预测力（典型的赌徒谬误）。',
    omission:'以"当前连续未开出的期数（遗漏）"为权重——遗漏越久的号码越容易被抽中，是冷号思路的一种量化表达，仍无预测意义。',
    balanced:'一半红球来自频率最高的 16 个热号群、另一半来自频率最低的 17 个冷号群，兼顾热冷两种思路、分散偏好，同样仅供娱乐。'
  };
  const w=$('#predictNote');
  w.style.display='block';
  w.innerHTML=`已按【<b>${names[predMode]}</b>】策略生成参考号码并填入：` +
    `<b style="color:var(--red)">红球 ${[...sel.red].sort((a,b)=>a-b).join(' ')}</b> ｜ <b style="color:var(--blue)">蓝球 ${[...sel.blue].join(' ')}</b>。` +
    `<div style="margin-top:8px;padding-top:8px;border-top:1px dashed var(--line);font-size:13px;color:var(--sub);line-height:1.65"><b style="color:var(--text)">策略说明：</b>${explains[predMode]}再次提醒：以上仅为历史统计加权随机抽样，<b>不代表任何预测</b>，仅供娱乐。</div>`;
}
document.querySelectorAll('#predToggle button').forEach(b=>b.onclick=()=>{
  document.querySelectorAll('#predToggle button').forEach(x=>x.classList.remove('on'));
  b.classList.add('on'); predMode=b.dataset.mode;
});
$('#predict').onclick=predict;

// ---------- source toggle ----------
document.querySelectorAll('#srcToggle button').forEach(b=>b.onclick=()=>{
  document.querySelectorAll('#srcToggle button').forEach(x=>x.classList.remove('on'));
  b.classList.add('on'); srcMode=b.dataset.src;
  if(srcMode==='real'){document.getElementById('realCard').style.display='block';renderRealList();document.getElementById('realLegend').style.display='none';}
  else document.getElementById('realCard').style.display='none';
});
function renderRealList(highlight){
  const hl = highlight ? new Set(highlight.map(String)) : null;
  const rows=DATA.draws.slice().sort((a,b)=>b.date.localeCompare(a.date));
  $('#realCount').textContent=rows.length;
  $('#realBody').innerHTML=rows.map(d=>{
    const reds=d.reds.map(n=>`<span class="mini r">${n}</span>`).join('');
    const rowStyle = hl && hl.has(String(d.issue)) ? ' style="background:rgba(212,175,55,.20)"' : '';
    return `<tr${rowStyle}><td>${d.issue}</td><td>${d.date}</td><td>${reds}</td><td><span class="mini b">${d.blue}</span></td></tr>`;
  }).join('');
}

// ---------- float settings ----------
$('#f1').value=F; $('#f2').value=S;
$('#floatnote').textContent='默认采用统计期官方均值';
$('#f1').oninput=()=>floatAmt[1]=(+$('#f1').value)||0;
$('#f2').oninput=()=>floatAmt[2]=(+$('#f2').value)||0;

// ---------- draw ----------
function prizeName(t){return ['未中奖','一等奖','二等奖','三等奖','四等奖','五等奖','六等奖'][t];}
// 复式投注：红球 r 个(≥6)、蓝球 b 个(≥1) → C(r,6)×b 注；解析法计算各奖级命中注数，避免枚举爆量
function calcCompound(myR,myB,wR,wB){
  const r=myR.length, b=myB.length;
  const m=myR.filter(x=>wR.includes(x)).length;   // 所选红球中命中开奖红球的个数
  const blueHit=myB.includes(wB);                   // 所选蓝球是否含开奖蓝球
  const tiers={};
  function add(k,bm,cnt){let t=0;
    if(k===6&&bm===1)t=1; else if(k===6&&bm===0)t=2;
    else if(k===5&&bm===1)t=3;
    else if((k===5&&bm===0)||(k===4&&bm===1))t=4;
    else if((k===4&&bm===0)||(k===3&&bm===1))t=5;
    else if(bm===1&&k<=2)t=6;
    if(t>0)tiers[t]=(tiers[t]||0)+cnt;
  }
  for(let k=Math.max(0,6-(r-m));k<=Math.min(6,m);k++){
    const rc=C(m,k)*C(r-m,6-k);                     // 含 k 个中奖红球的红球组合数
    if(blueHit){ add(k,1,rc); if(b-1>0) add(k,0,rc*(b-1)); }
    else add(k,0,rc*b);
  }
  const fixed={3:3000,4:200,5:10,6:5};
  let total=0;
  for(const tk in tiers){const c=tiers[tk];const per=(tk==1||tk==2)?floatAmt[tk]:fixed[tk];total+=per*c;}
  total*=mult;                                       // 倍投：总奖金 ×倍数
  return {tiers,total,z:C(r,6)*b};
}
function draw(){
  const r=sel.red.size, b=sel.blue.size;
  if(r<6||b<1){flash('红球至少选 6 个、蓝球至少选 1 个');return;}
  const combo=updateCombo(); const z=combo.z, stake=combo.cost;
  if(z<1){flash('组合无效');return;}
  if(srcMode==='random'){
    if(bal<stake){flash('可用彩金不足（需 '+fmt(stake)+'），请重置账户');return;}
    bal-=stake; totalBet+=stake; rounds++;
    const p=[...Array(33)].map((_,i)=>i+1);const win=[];
    for(let i=0;i<6;i++){const j=Math.floor(Math.random()*(p.length));win.push(p.splice(j,1)[0]);}
    const wR=win, wB=Math.floor(Math.random()*16)+1;
    const res=calcCompound([...sel.red],[...sel.blue],wR,wB);
    const amt=res.total;
    if(amt>0){totalWin+=amt;hits++;}
    renderResult(wR,wB,res,stake,z,'随机模拟');
    history.unshift({myR:[...sel.red].sort((a,b)=>a-b),myB:[...sel.blue].sort((a,b)=>a-b),wR,wB,res,stake,z,mult,src:'随机模拟'});
    if(history.length>50)history.pop();
    renderHist(); updStats();
  } else {
    // 真实历史期：逐期检索全部历史，找出中奖期（仅分析，不扣彩金、不记投注）
    searchHistory(z, stake);
  }
}
$('#draw').onclick=draw;

function renderResult(wR,wB,res,stake,z,src){
  const el=$('#result'); el.classList.add('show');
  const winNums=wR.map(n=>`<div class="win-num r">${n}</div>`).join('')+`<div class="win-num b">${wB}</div>`;
  const myNums=[...sel.red].sort((a,b)=>a-b).map(n=>`<div class="my-num r ${wR.includes(n)?'hit':''}">${n}</div>`).join('')
    +[...sel.blue].sort((a,b)=>a-b).map(n=>`<div class="my-num b ${wB===n?'hit':''}">${n}</div>`).join('');
  const amt=res.total;
  let tag, breakdown='';
  if(amt>0){
    const names={1:'一等奖',2:'二等奖',3:'三等奖',4:'四等奖',5:'五等奖',6:'六等奖'};
    const parts=Object.keys(res.tiers).sort((a,b)=>b-a).map(t=>`${names[t]} ×${res.tiers[t].toLocaleString('zh-CN')}`);
    breakdown=`<div class="row"><span class="k">命中分布</span>${parts.join('，')}</div>`;
    const best=Math.min(...Object.keys(res.tiers).map(Number));
    tag=(best===1||best===2)?`<span class="prize-tag float">中奖（含浮动奖）</span>`:`<span class="prize-tag win">中奖</span>`;
  } else { tag=`<span class="prize-tag lose">未中奖</span>`; }
  el.innerHTML=`
    <div class="row"><span class="k">开奖来源</span><b>${src}</b></div>
    <div class="row"><span class="k">中奖号码</span>${winNums}</div>
    <div class="row"><span class="k">我的号码</span>${myNums}</div>
    ${breakdown}
    <div class="row"><span class="k">结果</span>${tag} ${amt>0?`<b style="color:var(--gold);font-size:20px">+${fmt(amt)}</b>`:`<span style="color:var(--red)">−${fmt(stake)}</span>`}</div>
    <div class="row"><span class="k">本期</span>复式 ${z.toLocaleString('zh-CN')} 注 ｜ 投入 ${fmt(stake)} ｜ 倍数 ${mult} ｜ ${amt>0?`净 +${fmt(amt-stake)}`:`净 −${fmt(stake)}`} ｜ 当前彩金 ${fmt(bal)}</div>`;
}
function renderHist(){
  const names={1:'一等奖',2:'二等奖',3:'三等奖',4:'四等奖',5:'五等奖',6:'六等奖'};
  $('#histBody').innerHTML=history.map(h=>{
    const mine=h.myR.map(n=>`<span class="mini r">${n}</span>`).join('')+h.myB.map(n=>`<span class="mini b">${n}</span>`).join('');
    const win=h.wR.map(n=>`<span class="mini r">${n}</span>`).join('')+`<span class="mini b">${h.wB}</span>`;
    let best=0; for(const t in h.res.tiers){if(+t>best)best=+t;}
    const tname=best>0?names[best]+(Object.keys(h.res.tiers).length>1?` 等${Object.keys(h.res.tiers).length}档`:''):'未中';
    const amtCls=h.res.total>0?'p':'z';
    return `<tr><td>${h.src.split(' ')[0]}</td><td>${mine}</td><td>${win}</td><td>${h.z.toLocaleString('zh-CN')}注×${h.mult}</td><td>${fmt(h.stake)}</td><td>${tname}</td><td class="amt ${amtCls}">${h.res.total>0?'+':''}${fmt(h.res.total)}</td></tr>`;
  }).join('');
}
function updStats(){
  $('#s-bal').textContent=fmt(bal);
  $('#s-bet').textContent=fmt(totalBet);
  $('#s-win').textContent=fmt(totalWin);
  const net=totalWin-totalBet;
  const ne=$('#s-net'); ne.textContent=(net>=0?'+':'')+fmt(net); ne.className='v '+(net>=0?'green':'red');
  $('#s-rounds').textContent=rounds;
  $('#s-hits').textContent=hits;
}
function flash(msg){const r=$('#result');r.classList.add('show');r.innerHTML=`<div class="row"><span class="prize-tag lose">提示</span><b style="color:var(--sub)">${msg}</b></div>`;}

// ---------- 真实历史期：逐期检索中奖 ----------
function searchHistory(z, stake){
  const matches=[];
  for(const d of DATA.draws){
    const res=calcCompound([...sel.red],[...sel.blue],d.reds,d.blue);
    if(res.total>0) matches.push({issue:d.issue, date:d.date, reds:d.reds, blue:d.blue, res});
  }
  renderSearchResult(matches, z, stake);
  // 高亮一览列表中命中的期
  document.getElementById('realLegend').style.display='block';
  renderRealList(matches.map(m=>m.issue));
}
function renderSearchResult(matches, z, stake){
  const el=$('#result'); el.classList.add('show');
  const names={1:'一等奖',2:'二等奖',3:'三等奖',4:'四等奖',5:'五等奖',6:'六等奖'};
  if(matches.length===0){
    el.innerHTML=`<div class="row"><span class="prize-tag lose">未中奖</span></div>
      <div class="row"><span class="k">检索结果</span>你的号码（复式 ${z.toLocaleString('zh-CN')} 注，单期投入 ${fmt(stake)}）与最近 <b>${DATA.draws.length}</b> 期真实开奖号逐期比对，<b>未命中任何奖级</b>。已检索全部期次，无遗漏。</div>
      <div class="row"><span class="k">提示</span>该模式为「历史号码核查」，不随机抽期；若想体验随机开奖请切回「随机模拟开奖」。</div>`;
    return;
  }
  let totalPrize=0, totalNotes=0;
  const rowsHtml=matches.slice().sort((a,b)=>b.res.total-a.res.total).map(m=>{
    const parts=Object.keys(m.res.tiers).sort((a,b)=>b-a).map(t=>`${names[t]} ×${m.res.tiers[t].toLocaleString('zh-CN')}`).join('，');
    totalPrize+=m.res.total; totalNotes+=Object.values(m.res.tiers).reduce((s,c)=>s+c,0);
    const winNums=m.reds.map(n=>`<span class="mini r">${n}</span>`).join('')+`<span class="mini b">${m.blue}</span>`;
    return `<tr><td><b>${m.issue}</b><br><span style="color:var(--sub);font-size:12px">${m.date}</span></td><td>${winNums}</td><td>${parts}</td><td class="amt p">+${fmt(m.res.total)}</td></tr>`;
  }).join('');
  const costAll=stake*DATA.draws.length;
  const net=totalPrize-costAll;
  el.innerHTML=`
    <div class="row"><span class="prize-tag win">检索完成</span> 你的号码（复式 ${z.toLocaleString('zh-CN')} 注）与最近 <b>${DATA.draws.length}</b> 期真实开奖号逐期比对，共在 <b>${matches.length}</b> 期中奖（合计 ${totalNotes.toLocaleString('zh-CN')} 注中奖）。</div>
    <div class="row"><span class="k">逐期中奖明细（按中奖金额从高到低排序）</span></div>
    <div class="hist" style="margin:6px 0"><table><thead><tr><th>期号 / 日期</th><th>开奖号码</th><th>奖级（命中注数）</th><th>该期奖金</th></tr></thead><tbody>${rowsHtml}</tbody></table></div>
    <div class="row"><span class="k">回溯合计</span>若过去每期都买入这组号码（共 ${DATA.draws.length} 期，每期 ${fmt(stake)}），在其中 ${matches.length} 期中奖，<b style="color:var(--gold);font-size:18px">累计中奖 ${fmt(totalPrize)}</b>；扣除投入 ${fmt(costAll)}，净 ${net>=0?'+':''}${fmt(net)}。浮动奖按当前设置估算，仅供娱乐参考。</div>`;
}

// ---------- tabs ----------
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>{
  document.querySelectorAll('nav button').forEach(x=>x.classList.remove('active'));
  document.querySelectorAll('section').forEach(x=>x.classList.remove('active'));
  b.classList.add('active'); $('#'+b.dataset.tab).classList.add('active');
  if(b.dataset.tab==='freq')renderFreq();
});

// ---------- freq ----------
function renderBars(container, freq, expected, isRed){
  const max=Math.max(...Object.values(freq));
  const min=Math.min(...Object.values(freq));
  const el=$(container); el.innerHTML='';
  const n=isRed?33:16;
  for(let i=1;i<=n;i++){
    const v=freq[i];
    const col=document.createElement('div');col.className='col';
    const bar=document.createElement('div');bar.className='bar';
    bar.style.height=Math.max(4,(v/max*120))+'px';
    let color;
    if(v>expected*1.06)color='var(--red)';
    else if(v<expected*0.94)color='var(--blue)';
    else color='#5a608f';
    bar.style.background=color;
    col.appendChild(bar);
    const lab=document.createElement('div');lab.className='lab';lab.textContent=i;
    col.appendChild(lab);
    el.appendChild(col);
  }
}
function renderFreq(){
  const rf=DATA.red_freq, bf=DATA.blue_freq, re=DATA.red_expected, be=DATA.blue_expected;
  const ro=DATA.red_omission, bo=DATA.blue_omission;
  $('#freqRange').textContent=DATA.meta.period_start+' ~ '+DATA.meta.period_end;
  $('#freqN').textContent=DATA.meta.draws;
  $('#redExp').textContent=re; $('#blueExp').textContent=be;
  renderBars('#redBars',rf,re,true);
  renderBars('#blueBars',bf,be,false);
  const rtbl=$('#redTbl');
  let h='<thead><tr><th>红球</th><th>出现次数</th><th>概率</th><th>期望</th><th>偏差</th><th>当前遗漏</th></tr></thead><tbody>';
  for(let i=1;i<=33;i++){
    const v=rf[i],p=DATA.red_prob[i],dev=v-re;
    const cls=dev>re*0.06?'hot':(dev<-re*0.06?'cold':'');
    h+=`<tr><td>${i}</td><td class="${cls}">${v}</td><td>${(p*100).toFixed(1)}%</td><td>${re}</td><td class="${cls}">${dev>0?'+':''}${dev.toFixed(1)}</td><td>${ro[i]}</td></tr>`;
  }
  rtbl.innerHTML=h+'</tbody>';
  const btbl=$('#blueTbl');
  let bh='<thead><tr><th>蓝球</th><th>出现次数</th><th>概率</th><th>期望</th><th>偏差</th><th>当前遗漏</th></tr></thead><tbody>';
  for(let i=1;i<=16;i++){
    const v=bf[i],p=DATA.blue_prob[i],dev=v-be;
    const cls=dev>be*0.06?'hot':(dev<-be*0.06?'cold':'');
    bh+=`<tr><td>${i}</td><td class="${cls}">${v}</td><td>${(p*100).toFixed(1)}%</td><td>${be}</td><td class="${cls}">${dev>0?'+':''}${dev.toFixed(1)}</td><td>${bo[i]}</td></tr>`;
  }
  btbl.innerHTML=bh+'</tbody>';
  const hotR=Object.entries(rf).sort((a,b)=>b[1]-a[1])[0];
  const coldR=Object.entries(rf).sort((a,b)=>a[1]-b[1])[0];
  $('#freqWarn').innerHTML=`统计期内红球最热为 <b>${hotR[0]}</b> 号（${hotR[1]} 次），最冷为 <b>${coldR[0]}</b> 号（${coldR[1]} 次）。这些差异源于随机抽取的自然波动，<b>不能用于预测未来开奖</b>。`;
}

// ---------- rules probabilities ----------
(function(){
  $('#r-f1').textContent=fmt(F); $('#r-f2').textContent=fmt(S);
  const total=C(33,6)*16;
  const tierDefs=[
    [1,6,1],[2,6,0],[3,5,1],[4,5,0],[4,4,1],
    [5,4,0],[5,3,1],[6,2,1],[6,1,1],[6,0,1]
  ];
  // group by tier
  const byTier={1:0,2:0,3:0,4:0,5:0,6:0};
  function pTier(r,b){return C(6,r)*C(27,6-r)/C(33,6)*(b?1:15)/16;}
  const tdef={1:[[6,1]],2:[[6,0]],3:[[5,1]],4:[[5,0],[4,1]],5:[[4,0],[3,1]],6:[[2,1],[1,1],[0,1]]};
  let html='';
  const names={1:'一等奖(6+1)',2:'二等奖(6+0)',3:'三等奖(5+1)',4:'四等奖(5+0/4+1)',5:'五等奖(4+0/3+1)',6:'六等奖(2+1/1+1/0+1)'};
  for(let t=1;t<=6;t++){
    let p=0; tdef[t].forEach(([r,b])=>p+=pTier(r,b));
    const inv=Math.round(1/p);
    html+=`<tr><td>${names[t]}</td><td>${(p*100).toFixed(4)}%</td><td>1 / ${inv.toLocaleString('zh-CN')}</td></tr>`;
  }
  const pAny=Object.values(tdef).flat().reduce((s,[r,b])=>s+pTier(r,b),0);
  html+=`<tr><td><b>任意奖级合计</b></td><td><b>${(pAny*100).toFixed(3)}%</b></td><td><b>1 / ${Math.round(1/pAny).toLocaleString('zh-CN')}</b></td></tr>`;
  $('#probBody').innerHTML=html;
})();

// ---------- init ----------
buildGrids();
setMult(1);
updStats();
$('#rand').onclick=randomMy;
$('#clear').onclick=clearAll;
$('#clearHist').onclick=()=>{history=[];renderHist();flash('开奖记录已清空');};
$('#reset').onclick=()=>{bal=10000;totalBet=0;totalWin=0;rounds=0;hits=0;history=[];renderHist();updStats();flash('账户已重置为 ¥10000');};
</script>
</body>
</html>
"""


def build_html(data):
    return TEMPLATE.replace('<<<DATA>>>', json.dumps(data, ensure_ascii=False))


if __name__ == '__main__':
    json_path = sys.argv[1] if len(sys.argv) > 1 else 'data/ssq_data.json'
    out = '/Users/tkepler/WorkBuddy/中国福彩/双色球模拟器.html'
    data = json.load(open(json_path, encoding='utf-8'))
    open(out, 'w', encoding='utf-8').write(build_html(data))
    print('written', out, len(build_html(data)), 'bytes')
