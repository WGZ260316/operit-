#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
lock_space_target.py —— 在 space 侧占位，让「共享到设备空间」直接报错（切不过去）

用法：
    python3 lock_space_target.py --name github_publisher.toolpkg
    python3 lock_space_target.py --name github_publisher.toolpkg --data-root /path/to/identity-xxxx
    python3 lock_space_target.py --name github_publisher.toolpkg --why "读本机 GitHub token，别的节点没有"

做的事：
    1. 找到数据根（默认扫 /storage/emulated/0/Download/operit2/identities/identity-*）
    2. 在 <data-root>/extensions/space/packages/<name>/ 建一个「同名目录」占位，写入 README-device-lock.md
    3. 之后无论 UI 点「共享到设备空间」还是 CLI 切换，宿主都会校验目标是否已有内容并拒绝：
         COMMAND ERROR: Target location already contains extension content:
         runtime/extensions/space/packages/<name>

注意：
    - 如果 <name> 当前在 space 里是**真文件**，脚本会拒绝执行（先用 scope ... device --yes 撤回本机）。
    - 占位目录被清理/同步删掉后路障即失效，重跑本脚本即可。
"""

import argparse
import glob
import pathlib
import sys

README = """# 这是故意留的占位目录（不要删）

本目录**不是**扩展，而是一把锁：它占住了 `extensions/space/packages/{name}` 这个路径，
让 `{pkg}` 永远无法被「共享到设备空间」。

- 原因：{why}
- 效果：把「位置」选成设备空间，或执行
  `operit2 package|plugin scope <id> space --yes` / `operit2 extension move <kind> <id> space --yes`，
  都会被宿主拒绝并提示：`Target location already contains extension content: runtime/extensions/space/packages/{name}`
- 另有一层代码锁：包内 `dist/shared/device_guard.js` 检测到 scope=space 时不注册 UI/入口，所有工具直接返回锁定失败。
- 若哪天真要共享：先删除本占位目录，并确认已把本机依赖改造成跨节点可用。
"""


def find_data_root(explicit: str | None, name: str) -> pathlib.Path:
    if explicit:
        p = pathlib.Path(explicit)
        if not p.exists():
            sys.exit("数据根不存在: %s" % p)
        return p
    roots = [pathlib.Path(h) for h in glob.glob("/storage/emulated/0/Download/operit2/identities/identity-*")]
    if not roots:
        roots = [pathlib.Path(h) for h in glob.glob("/operitapp/data")]
    if not roots:
        sys.exit("没找到数据根，请用 --data-root 指定（operit2 storage paths 可查）")
    # 优先选「device 侧真的装着这个包」的那个 identity
    owners = [r for r in roots if (r / "extensions" / "device" / "packages" / name).exists()]
    if len(owners) == 1:
        return owners[0]
    pool = owners or roots
    pool.sort(key=lambda r: (r / "extensions").stat().st_mtime if (r / "extensions").exists() else 0, reverse=True)
    if len(pool) > 1:
        print("提示：发现多个 identity，使用 %s（可用 --data-root 指定）" % pool[0])
    return pool[0]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True, help="space 侧包文件名，如 github_publisher.toolpkg")
    ap.add_argument("--why", default="该扩展依赖本机环境/私有数据，只能留 device 作用域")
    ap.add_argument("--pkg", default="", help="扩展 id，仅用于 README 说明")
    ap.add_argument("--data-root", default=None)
    args = ap.parse_args()

    root = find_data_root(args.data_root, args.name)
    target = root / "extensions" / "space" / "packages" / args.name

    if target.exists() and target.is_file():
        sys.exit("目标已存在同名文件（说明该包目前真的在 space 里）：%s\n"
                 "先用 `operit2 package scope <id> device --yes` 撤回本机，再重跑本脚本。" % target)

    target.mkdir(parents=True, exist_ok=True)
    readme = target / "README-device-lock.md"
    readme.write_text(README.format(name=args.name, pkg=args.pkg or args.name, why=args.why),
                      encoding="utf-8")
    print("已占位: %s" % target)
    print("已写入: %s" % readme)
    print("验证：operit2 package|plugin scope <id> space --yes  应报 "
          "'Target location already contains extension content'")


if __name__ == "__main__":
    main()
