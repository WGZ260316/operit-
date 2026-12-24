"use strict";
// device_guard.js —— 模板：本机锁定（device-only lockdown）
// 由「禁止插件脚本共享到空间 / templates/apply_device_lock.py」注入到目标 toolpkg 的 dist/shared/ 下。
// __PKG_ID__ 会被替换成实际的扩展 id（package id 或 plugin id）。
//
// 原理：宿主在注册与运行期用 ToolPkg.getConfigDir(<pkg>) 返回当前作用域对应的配置目录，
//       scope=device → .../extensions/device/plugins/configs/<pkg>
//       scope=space  → .../extensions/space/plugins/configs/<pkg>
// 只有 device 才放行；space 或无法确认为 device 时一律拒载。

const PACKAGE_ID = "__PKG_ID__";
const SPACE_RE = /(^|[\\/])space([\\/]|$)/;
const DEVICE_RE = /(^|[\\/])device([\\/]|$)/;

function configDir() {
    try {
        if (typeof ToolPkg !== "undefined" && typeof ToolPkg.getConfigDir === "function") {
            return String(ToolPkg.getConfigDir(PACKAGE_ID) || "");
        }
    }
    catch (e) { /* ignore */ }
    return "";
}

function localDataDir() {
    try {
        if (typeof ToolPkg !== "undefined" && typeof ToolPkg.getLocalDataDir === "function") {
            return String(ToolPkg.getLocalDataDir() || "");
        }
    }
    catch (e) { /* ignore */ }
    return "";
}

/** 当前安装作用域是否为 space（同步区） */
function inSpaceScope() {
    return SPACE_RE.test(configDir());
}

/** 当前安装作用域是否为 device（仅本机） */
function inDeviceScope() {
    return DEVICE_RE.test(configDir());
}

/** 返回锁定原因；空字符串表示允许运行 */
function lockReason() {
    if (inSpaceScope()) {
        return PACKAGE_ID + " 已锁定为仅本机(device)运行：当前作用域为 space，已阻止注册与执行。";
    }
    if (!inDeviceScope()) {
        return PACKAGE_ID + " 已锁定为仅本机(device)运行：无法确认 device 作用域（configDir=" + configDir() + "），已阻止注册与执行。";
    }
    return "";
}

function isLocked() {
    return lockReason() !== "";
}

/** 工具调用统一拦截：锁定态返回失败结果，未锁定返回 null */
function blockedResult() {
    const reason = lockReason();
    if (!reason) return null;
    return { success: false, message: reason, data: { locked: true, scope: inSpaceScope() ? "space" : "unknown" } };
}

module.exports = {
    PACKAGE_ID,
    configDir,
    localDataDir,
    inSpaceScope,
    inDeviceScope,
    lockReason,
    isLocked,
    blockedResult
};
