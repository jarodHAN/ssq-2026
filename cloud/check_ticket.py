#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""兼容入口：等价于 `python3 challenge_period.py cycle`
（核验已开奖的挑战票 → 为下一期生成挑战票 → 刷新《2026年度统计与一注挑战.html》）。

需联网，Bash 须 dangerouslyDisableSandbox:true。
"""
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from challenge_period import main  # noqa: E402

if __name__ == '__main__':
    sys.exit(main(['cycle']))
