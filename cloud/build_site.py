#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成并（可选）发布微信内可打开的静态站点 site/。

- 调用 build_report_2026.py 重新生成最新报告
- 复制为 site/index.html（入口页；目录另含 cover.svg / favicon.svg）
- 加 --publish 时发布到 GitHub 仓库 jarodHAN/ssq-2026（GitHub Pages）
  线上地址：https://jarodhan.github.io/ssq-2026/

发布实现：优先用 GitHub REST Contents API（api.github.com 更稳定），
凭据取自本机 git credential（osxkeychain）；失败时回退 git commit + push。
用法：
  python3 build_site.py            # 仅本地生成 site/
  python3 build_site.py --publish  # 生成 + 发布（联网需 dangerouslyDisableSandbox:true）
"""
import os, sys, json, base64, hashlib, shutil, subprocess, urllib.request, datetime

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import build_report_2026 as br  # noqa: E402
import learn_lab as lab  # noqa: E402

SITE = os.path.join(BASE, 'site')
SITE_URL = 'https://jarodhan.github.io/ssq-2026/'
OWNER, REPO, BRANCH = 'jarodHAN', 'ssq-2026', 'main'
FILES = ['index.html', 'learn.html', 'cover.svg', 'favicon.svg']


def _git_credential():
    """优先从本机 git credential 取凭据；云沙箱等无 keychain 环境可用
    GITHUB_TOKEN / GH_TOKEN 环境变量提供（公开仓库仅需 contents 写权限）。"""
    user = pw = ''
    try:
        p = subprocess.run(['git', 'credential', 'fill'], input='protocol=https\nhost=github.com\n\n',
                           capture_output=True, text=True, timeout=10)
        for line in p.stdout.splitlines():
            if line.startswith('username='):
                user = line.split('=', 1)[1]
            elif line.startswith('password='):
                pw = line.split('=', 1)[1]
    except Exception:
        pass
    if not pw:
        pw = os.environ.get('GITHUB_TOKEN') or os.environ.get('GH_TOKEN') or ''
        user = user or 'x-access-token'
    return user, pw


def _api(method, path, token, payload=None):
    url = 'https://api.github.com' + path
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        'Authorization': 'token ' + token, 'Accept': 'application/vnd.github+json',
        'Content-Type': 'application/json', 'User-Agent': 'ssq-site-publisher'})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read().decode() or '{}')


def _blob_sha(data):
    return hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest()


def publish_api():
    user, token = _git_credential()
    if not token:
        raise RuntimeError('no git credential')
    default_branch_ok = False
    changed = 0
    for name in FILES:
        local = open(os.path.join(SITE, name), 'rb').read()
        try:
            meta = _api('GET', '/repos/%s/%s/contents/%s?ref=%s' % (OWNER, REPO, name, BRANCH), token)
            sha = meta.get('sha')
        except Exception:
            sha = None
        if sha and sha == _blob_sha(local):
            continue
        payload = {'message': 'Update %s (%s)' % (name, datetime.datetime.now().strftime('%Y-%m-%d %H:%M')),
                   'content': base64.b64encode(local).decode(), 'branch': BRANCH}
        if sha:
            payload['sha'] = sha
        _api('PUT', '/repos/%s/%s/contents/%s' % (OWNER, REPO, name), token, payload)
        changed += 1
        default_branch_ok = True
    if changed:
        print('OK 已通过 GitHub API 发布 %d 个文件：%s（约 1 分钟内生效）' % (changed, SITE_URL))
    else:
        print('INFO 线上内容已是最新，无需发布。')


def publish_git():
    def run(*args):
        r = subprocess.run(['git', '-C', SITE, '-c', 'http.version=HTTP/1.1'] + list(args),
                           capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError((r.stderr or r.stdout).strip())
        return (r.stdout or '').strip()
    run('add', *FILES)
    if not run('status', '--porcelain'):
        print('INFO 站点内容无变化，无需推送。')
        return
    run('commit', '-m', 'Update site content (%s)' % datetime.datetime.now().strftime('%Y-%m-%d %H:%M'))
    run('push', 'origin', 'main')
    print('OK 已推送到 GitHub Pages：%s（约 1 分钟内生效）' % SITE_URL)


def main():
    br.main()
    lab.sync()  # 同步学习实验并写出 自我学习观察.html / learn.html / site/learn.html
    os.makedirs(SITE, exist_ok=True)
    dst = os.path.join(SITE, 'index.html')
    shutil.copyfile(br.OUT, dst)
    print('OK 站点入口已更新：%s（%d 字节）' % (dst, os.path.getsize(dst)))
    lp = os.path.join(SITE, 'learn.html')
    if os.path.exists(lp):
        print('OK 学习观察页已更新：%s（%d 字节）' % (lp, os.path.getsize(lp)))
    if '--publish' in sys.argv:
        try:
            publish_api()
        except Exception as e:
            print('WARN API 发布失败（%s），尝试 git push…' % e)
            publish_git()


if __name__ == '__main__':
    main()
