# 双色球 2026 年度盘点与每期一注挑战 — 云电脑（云端沙箱）交接说明

本目录是项目的**云电脑可运行副本**：纯 Python 3 标准库，无第三方依赖（不需要 pip install）。
数据来源：500 彩票网历史开奖（`https://datachart.500.com/ssq/history/newinc/history.php`）。

> 仅供娱乐与概率科普：双色球每期独立随机，历史统计不能预测开奖号码，切勿据此投注。

## 一、在云电脑上首次运行

1. 把仓库拉到云工作目录（公开仓库，无需凭据）：

```bash
git clone --depth 1 https://github.com/jarodHAN/ssq-2026.git ssq-2026
cd ssq-2026/cloud
```

若云沙箱访问 GitHub 缓慢，可改用压缩包镜像：

```bash
curl -L -o ssq.tar.gz https://gh-proxy.com/https://github.com/jarodHAN/ssq-2026/archive/refs/heads/main.tar.gz
tar -xzf ssq.tar.gz && cd ssq-2026-main/cloud
```

2. 执行一期任务（抓取官方开奖 → 核验账本 → 生成下一期票 → 刷新报告）：

```bash
python3 challenge_period.py cycle
```

3. 生成可部署的站点目录（`site/index.html`，可选）：

```bash
python3 build_site.py
```

4. 交付产物：`2026年度统计与一注挑战.html`（用 present_files 发给用户查看）。

## 二、首条「云电脑任务」提示词（复制给云端任务）

```text
这是一个双色球年度统计 + 每期一注随机挑战项目（纯 Python 标准库）。请先准备代码：
git clone --depth 1 https://github.com/jarodHAN/ssq-2026.git ssq-2026 && cd ssq-2026/cloud
（若当前目录已有 cloud/ 则进入并在需要时 git pull）

然后执行：
1) python3 challenge_period.py cycle
   —— 抓取 500 彩票网最新开奖；核验 data/challenge_ledger.json 中已开奖但未核验的期次（奖级、奖金）；
      为下一期用 secrets 生成 1 注挑战票（已有不动）；刷新《2026年度统计与一注挑战.html》。
2) python3 build_site.py
   —— 生成 site/index.html（与年度报告同内容）。
3) 用 present_files 交付《2026年度统计与一注挑战.html》，并简洁汇报：
   - 本次核验期号、官方开奖号码、挑战票号码、红/蓝命中情况、是否中奖、奖级与奖金；
   - 账本累计已核验期数、投入、中奖次数、累计奖金；
   - 下一期挑战票与开奖日；
   - 线上站点 https://jarodhan.github.io/ssq-2026/ 是否已更新（见第 4 步）。
4) 若已启用 GitHub 连接器（且有写权限），把 site/index.html 的内容更新到仓库
   jarodHAN/ssq-2026 的 main 分支根目录 index.html（提交说明如 "Update site (YYYY-MM-DD)"），
   并确认线上 https://jarodhan.github.io/ssq-2026/ 约 1 分钟后生效；
   若没有连接器或没有凭据，跳过发布并如实说明“站点未更新，仅交付了云端报告产物”。
5) 若输出含 PENDING（尚未开奖）或 ERROR，如实说明，不要编造结果。

约束：严禁修改已生成的历史挑战票；只允许追加下一期新票；不要暗示号码有预测能力。
```

## 三、配置云端定时任务（电脑关机也能跑）

在 WorkBuddy 客户端切到 **云电脑** 模式 → 左侧「定时任务」→「新建」→ 选择**云端**定时任务，周期设为：

- 每周 **周二、周四、周日 22:45**（Asia/Shanghai，双色球开奖夜）
- 名称：`双色球 · 每期一注挑战（云端）`

提示词（自包含，可直接粘贴）：

```text
执行双色球「每期一注挑战」周期任务并把结果交付给用户。
1. 准备代码（云沙箱没有本地文件，必须每次从仓库获取或更新）：
   if [ -d cloud ]; then cd cloud && git pull --ff-only || true; else
     git clone --depth 1 https://github.com/jarodHAN/ssq-2026.git ssq-2026 && cd ssq-2026/cloud; fi
   若 GitHub 不通，改用：
   curl -L -o ssq.tar.gz https://gh-proxy.com/https://github.com/jarodHAN/ssq-2026/archive/refs/heads/main.tar.gz && tar -xzf ssq.tar.gz && cd ssq-2026-main/cloud
2. 运行 python3 challenge_period.py cycle，再运行 python3 build_site.py。
3. 向用户汇报（中文，结论先行）：本次核验期号与开奖号码、挑战票、命中情况、奖级奖金；
   账本累计战绩；下一期票号与开奖日；是否仍待开奖（PENDING）。
4. 用 present_files 交付《2026年度统计与一注挑战.html》。
5. 若启用 GitHub 连接器，把 site/index.html 更新到仓库根目录 index.html 并提交；
   否则说明未更新线上站点。
6. 严禁修改历史挑战票；仅供娱乐，不暗示号码可预测。
```

> 说明：云端沙箱无法读取这台 Mac 的本地文件，所以代码与账本以 GitHub 仓库为唯一事实来源。
> 如果云端定时任务每次都是全新沙箱，请把更新后的 `data/challenge_ledger.json`、`data/raw_2026.json`
> 以及（如有）`site/index.html` 一并提交回仓库，保证下一期能接续账本。

## 四、目录结构

```
cloud/
├── CLOUD_TASK.md             本说明
├── challenge_period.py       cycle / ensure：核验上期 + 生成下期票 + 刷新报告 + 同步学习实验
├── learn_lab.py              自我学习实验：预登记 5 专家 + Hedge 学习器，逐期评分并生成《自我学习观察.html》/learn.html
├── build_report_2026.py      年度报告生成器（读 data/raw_2026.json + data/challenge_ledger.json）
├── update_data.py            500 彩票网抓取/解析（curl 优先 + urllib 重试）
├── build_site.py             生成 site/index.html；--publish 用 GitHub Contents API 发布
├── check_ticket.py           challenge_period cycle 的旧封装
├── build_ssq.py              双色球模拟器页面模板（update_data 依赖）
├── data/
│   ├── raw_2026.json         2026 年开奖记录（含销量、一二等奖注数/奖金）
│   ├── challenge_ledger.json 每期挑战账本（票 + 核验结果；唯一事实来源）
│   ├── ssq_data.json         150 期滚动统计兜底数据
│   ├── learning_log.json     学习实验日志（预登记 + 逐期评分 + 权重）
│   ├── challenge_26149.json / result_26149.json  首期兼容文件
└── site/                     cover.svg / favicon.svg（index.html 由 build_site 生成）
```

## 五、云端发布凭据

`build_site.py --publish` 需要 GitHub 写权限，按以下顺序取凭据：
1. 本机 `git credential fill`（Mac 本机 keychain）；
2. 环境变量 `GITHUB_TOKEN` 或 `GH_TOKEN`（云沙箱若配置了 Secret 可用）。

云端任务更推荐直接用 **GitHub 连接器** 更新仓库根目录的 `index.html`，不需要把 token 写进脚本。
