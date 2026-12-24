#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_device_lock.py —— 给任意 .toolpkg 注入 device-only 锁（禁止进 space 后仍能运行）

用法：
    python3 apply_device_lock.py --pkg-id com.operit.example --file /path/xxx.toolpkg
    python3 apply_device_lock.py --pkg-id com.operit.example --file /path/xxx.toolpkg --out /path/xxx.locked.toolpkg
    python3 apply_device_lock.py --pkg-id com.operit.example --file /path/xxx.toolpkg --no-backup

它做四件事：
  1. 备份原包为 <file>.v<原版本>.bak.toolpkg（除非 --no-backup）
  2. 往包内 dist/shared/device_guard.js 写入本机锁模块（PACKAGE_ID 自动填）
  3. 在每个 dist/*.js（main.js、dist/packages/*.js）末尾追加一段包装代码：
       - 名字含 register 的导出（registerToolPkg 等）→ 锁定态直接 return false（不注册 UI/入口）
       - 其它导出（工具函数）→ 锁定态直接返回 {success:false, message:锁定原因}
  4. manifest.json 版本追加 "-device-lock"，描述里加一行说明；去掉过期的 .toolpkg-cache-signature

注入完成后：
    operit2 package import <out 或原路径>
    python3 lock_space_target.py --name <包文件名>          # 再补一层「切不过去」的路障
"""

import argparse
import json
import pathlib
import shutil
import sys
import zipfile

HERE = pathlib.Path(__file__).resolve().parent
TEMPLATE_GUARD = HERE / "device_guard.js"

WRAPPER = """
/* ===== device-lock injected by apply_device_lock.py (safe to keep on re-pack) ===== */
(function () {
    try {
        var __dg = require("__REL__/device_guard.js");
        if (typeof exports === "object" && exports) {
            var __keys = Object.keys(exports);
            for (var __i = 0; __i < __keys.length; __i++) {
                var __k = __keys[__i];
                var __fn = exports[__k];
                if (typeof __fn !== "function") continue;
                if (/register/i.test(__k)) {
                    exports[__k] = (function (orig) {
                        return function () {
                            var r = __dg.lockReason();
                            if (r) {
                                try { console.log(r); } catch (e) { }
                                return false;
                            }
                            return orig.apply(this, arguments);
                        };
                    })(__fn);
                }
                else {
                    exports[__k] = (function (orig) {
                        return async function () {
                            var b = __dg.blockedResult();
                            if (b) return b;
                            return orig.apply(this, arguments);
                        };
                    })(__fn);
                }
            }
        }
    }
    catch (e) {
        try { console.log("[device-lock] inject failed: " + e); } catch (e2) { }
    }
})();
/* ===== device-lock end ===== */
"""

MARK = "device-lock injected by apply_device_lock.py"


def build_guard(pkg_id: str) -> str:
    if not TEMPLATE_GUARD.exists():
        sys.exit("模板缺失: %s" % TEMPLATE_GUARD)
    return TEMPLATE_GUARD.read_text(encoding="utf-8").replace("__PKG_ID__", pkg_id)


def rel_for(entry_name: str) -> str:
    """dist/main.js -> ./shared ; dist/packages/x.js -> ../shared"""
    parts = entry_name.split("/")[:-1]          # 去掉文件名，剩目录层级
    # 入口都在 dist 下，相对 shared/ 的路径 = 从该文件所在目录回退到 dist
    depth = max(len(parts) - 1, 0)              # dist 本身算 0
    return "./shared" if depth == 0 else "../" * depth + "shared"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg-id", required=True, help="扩展 id（package/plugin id）")
    ap.add_argument("--file", required=True, help="目标 .toolpkg 路径")
    ap.add_argument("--out", help="输出路径，默认覆盖原文件")
    ap.add_argument("--no-backup", action="store_true")
    args = ap.parse_args()

    src = pathlib.Path(args.file).resolve()
    out = pathlib.Path(args.out).resolve() if args.out else src
    if not src.exists():
        sys.exit("找不到包: %s" % src)

    with zipfile.ZipFile(src) as z:
        entries = {n: z.read(n) for n in z.namelist() if not n.endswith("/")}

    # manifest
    mf_name = "manifest.json"
    mf = json.loads(entries[mf_name].decode("utf-8"))
    old_ver = str(mf.get("version") or "0")
    if not old_ver.endswith("-device-lock"):
        mf["version"] = old_ver + "-device-lock"
    note_zh = "已锁定为仅本机(device)运行：在 space 作用域下不注册任何 UI/入口，所有工具直接返回锁定失败。"
    note_en = "Locked to device scope only: no UI/entry registration and all tools fail fast when installed in space."
    desc = mf.get("description")
    if isinstance(desc, dict):
        for key, note in (("zh", note_zh), ("en", note_en), ("default", note_en)):
            if key in desc and note not in desc[key]:
                desc[key] = note + desc[key]
    entries[mf_name] = json.dumps(mf, ensure_ascii=False, indent=2).encode("utf-8")

    # guard 模块
    entries["dist/shared/device_guard.js"] = build_guard(args.pkg_id).encode("utf-8")

    # 包装 dist 下的入口 js
    injected = []
    for name in list(entries):
        if not name.endswith(".js"):
            continue
        # 只包装入口文件：dist/main.js 与 dist/packages/*.js。
        # shared/ 下的内部模块不能包，否则内部调用会拿到 Promise 而不是原返回值。
        if not (name == "dist/main.js" or name.startswith("dist/packages/")):
            continue
        text = entries[name].decode("utf-8", "replace")
        if MARK in text:
            continue
        text += WRAPPER.replace("__REL__", rel_for(name))
        entries[name] = text.encode("utf-8")
        injected.append(name)

    # 去掉过期缓存签名
    entries.pop(".toolpkg-cache-signature", None)

    if not args.no_backup:
        bak = src.with_suffix(".toolpkg")
        bak = bak.parent / ("%s.v%s.bak.toolpkg" % (bak.stem, old_ver))
        if not bak.exists():
            shutil.copy2(src, bak)
            print("备份: %s" % bak)

    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(entries):
            z.writestr(name, entries[name])

    print("已注入 device 锁: %s (version=%s)" % (out, mf["version"]))
    for n in injected:
        print("  wrapped: %s" % n)
    print("下一步：")
    print("  operit2 package import %s" % out)
    print("  python3 %s --name %s   # 补路障，让「共享到设备空间」直接报错"
          % (HERE / "lock_space_target.py", src.name))


if __name__ == "__main__":
    main()
