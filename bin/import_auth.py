#!/usr/bin/env python3
"""导入沃尔玛中国登录令牌（可选，商品查询匿名已通，令牌用于订单等个人数据）。

从 stdin 读 JSON：{"x_token": "..."}（也接受 X-Token / ut / token 键名）
写入 ~/.walmart-cn/auth.json（0600），不回显凭证值。
令牌获取：用户本人在 iPhone 用 Stream 抓沃尔玛微信小程序（优先小程序，
App 抓包无业务请求），令牌在 api-hyper 请求的 Authorization 头与
Cookie 的 ut 中同值（无 X-Token 头）；2026-12-21 真实令牌导入后
auth_status 探活已验证通过。有效期与互踢仍未验证。
抓包原文件含完整登录凭证，提取后应删除。
"""
import json
import os
import sys

AUTH_DIR = os.path.expanduser("~/.walmart-cn")
AUTH_PATH = os.path.join(AUTH_DIR, "auth.json")


def main():
    raw = sys.stdin.read().strip()
    if not raw:
        print('stdin 为空：请传入 {"x_token": "..."}', file=sys.stderr)
        return 1
    try:
        data = json.loads(raw)
    except Exception as e:
        print("JSON 解析失败: %s" % e, file=sys.stderr)
        return 1
    token = ""
    for key in ("x_token", "X-Token", "ut", "token"):
        token = str(data.get(key) or "").strip()
        if token:
            break
    if not token:
        print("缺少 x_token", file=sys.stderr)
        return 1
    os.makedirs(AUTH_DIR, mode=0o700, exist_ok=True)
    fd = os.open(AUTH_PATH, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump({"x_token": token}, f)
    os.chmod(AUTH_PATH, 0o600)
    print("已导入到 %s（0600），x_token 长度 %d" % (AUTH_PATH, len(token)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
