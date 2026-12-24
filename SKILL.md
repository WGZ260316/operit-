---
name: 禁止插件脚本共享到空间
description: 防止不适配的插件与脚本在设备空间里运行，避免其他节点因缺少本地依赖、权限、数据或版本不一致而报错、崩溃。覆盖扩展作用域(device/space/builtin)、被空间订阅的工作区与对话产出区，以及适配性判定、撤回本机、复核与防再犯。
---

# 禁止插件脚本共享到空间（别让不适配的包在别的节点跑）

> 核心目的：**空间是"会被其他节点加载执行"的同步区。插件或脚本只在本机适配，就别让它进空间**——
> 一旦同步过去，别的节点加载时会缺依赖、缺权限、缺数据、版本对不上，直接报错甚至让插件加载失败/崩溃。
> 这不是保密问题，是兼容性与稳定性问题。

---

## 一、什么时候用

- 要判断某个插件/脚本能不能进空间；
- 刚写了/刚装了一个插件脚本，想确认它只在本机；
- 某个节点突然报错、崩溃、插件加载失败，怀疑是空间里同步来的不适配包；
- 要把已经进空间的不适配包收回本机。

---

## 二、判定：什么叫"不适配"（先判定，再动手）

只要命中下面任意一条，就**必须留在 `device`，不能进空间**：

| 类型 | 具体表现 |
|------|----------|
| 绑定本机环境 | 写死本机绝对路径、包名、设备型号/序列号、特定 App（MT 管理器、Ubuntu、Termux） |
| 依赖本地权限 | 需要 root / Shizuku / 无障碍 / 悬浮窗 / 通知 / 定位 / 特定授权，别的节点没给 |
| 依赖未同步的数据 | 读 `plugin_data`、本地数据库、工作区文件、`.env`/API Key、模型配置、上次运行状态 |
| 依赖宿主版本 | 用了较新的 host API / 软件版本才有的字段、调用了新版才注册的工具 |
| 依赖本地运行时 | 调用 bash/python/java/ffmpeg、随包的 `.so`、arm64 专用二进制、系统自带命令 |
| 自带常驻副作用 | 启动即注册 Hook、定时任务、监听器、后台服务、UI 注入、改全局提示词——在别的节点上也会生效 |
| 会污染全局状态 | 改共享配置、写空间目录、覆盖同名扩展 |
| 同名不同版 | 两个节点版本号/文件不一致，同步后互相覆盖 |

反过来：**纯工具型、无本地依赖、不碰私有数据、各节点环境都一样的包，才适合 `space`**（随软件内置的 builtin 包本来就共享）。

---

## 三、"共享到空间"只有三条通道（实测）

### A. 扩展的 scope（主通道）

| scope | 含义 | 对不适配包 |
|-------|------|-----------|
| `device` | 仅本机加载 | ✅ 放这里 |
| `space` | 随设备空间同步给所有节点并加载 | ❌ 其他节点会中招 |
| `builtin` | 随软件内置、只读 | 天然一致，不用管 |

- 包本体在 `<data-root>/extensions/device/packages/`：单文件脚本 `xxx.js`，打包的 `xxx.toolpkg`。
- **`space` 就是共享操作**：`operit2 <package|plugin|skill|mcp> scope <id> space --yes`。
- 同步后会落到 `<data-root>/extensions/space/{packages,plugins,skills,records}`；`extensions/space/plugins/configs/<pluginId>/` 里的配置也会跟着走（配置写死本机路径时，别的节点直接读错）。
- 数据根用 `operit2 storage paths` 现查（带 `identity-...`，别写死）。

### B. 被空间订阅的工作区

`<data-root>/sync/workspace_subscriptions.json`、`sync/workspace_inventory.json` 里列出的目录会同步。
把 `.toolpkg` / `.js` 放进去，等同于共享。

### C. 对话产出区（chat_outputs）

每个产出目录的 `.operit/sync.json` 有 `ignoreFiles` / `exclude` / `maxFileBytes` / `maxTotalBytes`，主要是容量过滤。往产出区放脚本就是放进了同步区。

---

## 四、流程

### 1）先看现状（只读）

```text
operit2 extension list                  # 第三列是 scope
operit2 extension list --scope space    # 重点：现在谁在空间里
operit2 extension show package <id>     # scope + Source: 来源文件
operit2 storage paths                   # 现查数据根
operit2 workspace list                  # 有没有被空间订阅的工作区
```

再核对磁盘（列表可能滞后）：

```text
<data-root>/extensions/space/packages/      # 有你的 .toolpkg / 对应 js 就是已共享
<data-root>/extensions/space/plugins/configs/<pluginId>/
<data-root>/extensions/space/skills/
<data-root>/sync/workspace_subscriptions.json
```

对上第二节的判定表逐条问：这个包有没有本机依赖？有 → 不能在 space。

### 2）把不适配的收回本机（先确认，再执行）

```text
operit2 package scope <id> device --yes
operit2 plugin  scope <id> device --yes
operit2 skill   scope <id> device --yes
operit2 mcp     scope <id> device --yes
```

复核：`operit2 extension list --scope space` 里不该再有它；`extension show` 应是 `scope: device`。

**注意**：
- 撤回只改本机身份；**其他节点上已经同步过去的副本要单独到那台机器上撤回/删除**，否则它还在那边被加载报错。
- `extensions/space/` 里的残留文件手工删前再确认一次。

### 3）报错发生后的排查顺序

```text
operit2 log show                 # 先看最近的加载/运行错误
operit2 log package <id>         # 定位到具体包的报错
operit2 package show <id>        # 看描述、依赖、来源
operit2 extension list --scope space   # 是不是空间里的包引起的
operit2 package disable <id>     # 先禁用止血（必要时再改 scope）
operit2 package load <id>        # 确认本机包恢复可用
```

判断链条：报错节点上被加载的扩展 → 是不是 `space` 来的 → 是不是本机依赖型 → 收回 `device` → 干净重启一次。

### 4）防再犯

1. 新写/新装插件先看适配性：命中第二节任一条件就明确写进自己的规则——**只留 `device`**。
2. 新装后立刻 `operit2 extension show package <id>` 核对 scope，别顺手切 `space`。
3. 脚本/包别放进对话产出区和被空间订阅的工作区；要交付就给打好的 `.toolpkg` 单文件。
4. 真要让别的节点也能用：先确认这个包不依赖本机环境，再显式问用户"要不要共享到空间？"。
5. 想给别的节点用又必须依赖本地环境：改成各节点各自安装（各自 `device`），不要用空间同步。
6. 产出区必须放文件时，可在 `.operit/sync.json` 的 `exclude` 追加 `*.js`、`*.toolpkg`（保留原 `ignoreFiles`/`exclude`），改完确认同步清单里不再出现。
7. 写包时约定：把"本机依赖"写在描述里（需要的权限、外部程序、端口、绝对路径），下次一眼能判定。

### 5）用远程 MT MCP 快速核对/改文件（可选）

1. `mt_file_get_access_policy` 看 Home 与读写规则；
2. `mt_file_list` 看 `Download/operit2/identities/<identity>/extensions/space/...`；
3. `mt_file_search_text` 在 `.../extensions`、`.../sync` 下搜 `"scope"`、`toolpkg`、`.js"`；
4. 改 `SKILL.md`、`records/skill-*.json`、`.operit/sync.json` 前先 `mt_file_read_text` 取 `targetVersion`，改完 `mt_file_edit_text` 并回读确认。
   MCP 只覆盖 Home（`/storage/emulated/0`）内的实体路径，逻辑路径 `/operitapp/...` 用 `operit2 storage paths` 对照。

### 6）交付时交代三件事

1. 哪些包不适配、依据是什么；
2. 改了哪些（命令/文件）；
3. 复核结果，以及哪些需要在其他节点上处理。

---

## 五、自查清单

- [ ] `operit2 extension list --scope space` 里没有自己的、带本机依赖的包；
- [ ] `extensions/space/{packages,plugins,skills}` 磁盘上没有对应文件；
- [ ] 目标扩展 `extension show` 为 `scope: device`，且 `Source:` 在 device 目录下；
- [ ] 脚本/包没落在被空间订阅的工作区或对话产出区；
- [ ] 已提醒：其他节点上的副本要单独撤；
- [ ] 涉及 move / delete / 切 scope，用户已确认。

---

## 六、本机已判定：这些包只留 `device`

判定结果写死在这里，之后一看到包名就直接按结论执行，不必重走判定表。

| 包/扩展 | 结论 | 依据 |
|---------|------|------|
| `com.operit.github_publisher`（GitHub 发布） | **只留 `device`，禁止进 `space`** | 读本机 `config/preferences/github_auth_preferences.json` 里的 GitHub 认证（私有数据），按本机工作区路径打包 `.toolpkg` 并对外提交；在别的节点上无 token、路径也不存在，加载即失败 |

**已加代码级 device 锁（v0.5.3-device-lock）**：包内新增 `dist/shared/device_guard.js`，
用 `ToolPkg.getConfigDir('com.operit.github_publisher')` 判定安装作用域——

- 路径命中 `/space/` → `registerToolPkg()` 直接 `return false`（不注册 UI 路由/侧边栏/工具箱入口），
  4 个工具（`list_installables` / `github_check_auth` / `github_publish` / `main`）首行即返回锁定失败；
- 路径无法确认为 device（空值等）同样拦截，避免误在同步区执行；
- 只有 `/device/` 才放行。已实测：`package scope … space` 后 `tool exec` 直接报锁定，改回 `device` 立即恢复。

所以即使有人在下拉里把它选成「设备空间」，它在空间里也跑不起来；其它节点同步到的副本同样自我拒载。
需要更新市场版本时记得重打包并保留这段 guard（备份：`<data-root>/local_patch/github_publisher.v0.5.2.bak.toolpkg`）。

**再加一层「切不过去」的路障（占位目录）**：软锁之外，直接在目标路径放一个同名**目录**占位——

```text
<data-root>/extensions/space/packages/github_publisher.toolpkg/   # 目录，内含 README-device-lock.md
```

宿主在移动前会校验目标「是否已有内容」，于是三条切法全部被拒并弹出错误：

```text
operit2 package scope  com.operit.github_publisher space --yes
operit2 plugin  scope  com.operit.github_publisher space --yes
operit2 extension move package com.operit.github_publisher space --yes
→ Target location already contains extension content:
   runtime/extensions/space/packages/github_publisher.toolpkg
```

这是目前能做到的最接近「禁止共享」的形态：UI 里的「位置」下拉仍可点（宿主通用控件无法灰掉），
但一点「共享到设备空间」就报错、切不过去；且包内 device_guard 保证即使真被搬过去也不运行。
⚠️ 占位目录若被清理/同步删除，路障即失效——发现它没了就重建；`exclude` 里可以顺手排除它以免被同步清掉。

处置动作（已在本机执行）：

```text
operit2 extension show package com.operit.github_publisher   # 期望 scope: device，Source 在 device 目录
rmdir <data-root>/extensions/space/plugins/configs/com.operit.github_publisher
```

- 关键点：**`extensions/space/plugins/configs/<pluginId>/` 是独立于 scope 的第三条残留通道**——scope 已经是 `device`，空间里仍可能留着同名配置目录并继续同步，必须一起清掉。
- `config/preferences/github_auth_preferences.json` 里的 token 属私有数据，绝不能跟着共享。

---

## 七、模板：一键给任意 toolpkg 加「禁共享」锁

`templates/` 里是这次给 GitHub 发布器做的整套锁，可复用到任何「只适配本机」的 toolpkg。

| 文件 | 作用 |
|------|------|
| `templates/device_guard.js` | 锁模块本体（`__PKG_ID__` 会被替换）。用 `ToolPkg.getConfigDir(<pkg>)` 判作用域：命中 `/space/` 或确认不了 device → `lockReason()` 非空。导出 `lockReason / isLocked / blockedResult / inSpaceScope / inDeviceScope` |
| `templates/apply_device_lock.py` | 给 `.toolpkg` 注入上面这层锁并重打包（备份原包 / 版本号加 `-device-lock` / 描述加说明 / 去掉过期 `.toolpkg-cache-signature`） |
| `templates/lock_space_target.py` | 在 `extensions/space/packages/<同名>/` 放占位目录 + `README-device-lock.md`，让「共享到设备空间」直接报错、切不过去 |

### 7.1 注入代码锁

```bash
# 数据根先现查：operit2 storage paths ，或让它自己找（找 device 侧真的装着这个包的那个 identity）
python3 <skill-dir>/templates/apply_device_lock.py \
    --pkg-id com.operit.example \
    --file <data-root>/extensions/device/packages/example.toolpkg
```

脚本做三件事，实测可用：

1. 备份为 `example.v<旧版本>.bak.toolpkg`（同一个目录）；
2. 写入 `dist/shared/device_guard.js`；
3. 在 `dist/main.js` 与 `dist/packages/*.js` 末尾追加包装 IIFE：
   - 导出名含 `register` 的（`registerToolPkg` 等）→ 锁定态 `return false`，**不注册 UI 路由/侧边栏/工具箱入口**；
   - 其它导出（工具函数）→ 锁定态直接返回 `{success:false, message:锁原因, data:{locked:true}}`；
   - ⚠️ **不要包装 `dist/shared/**`**（内部模块被包后，内部调用会拿到 Promise 而不是原值），脚本已只挑入口文件。

然后 `operit2 package import <打好的 .toolpkg>`（导入会覆盖 device 侧同名包）。

### 7.2 补一层「切不过去」的路障

```bash
python3 <skill-dir>/templates/lock_space_target.py \
    --name example.toolpkg \
    --pkg com.operit.example \
    --why "为什么它不能进空间"
```

- 会在 `<data-root>/extensions/space/packages/example.toolpkg/` 建**同名目录**占位；
- 之后 UI 点「共享到设备空间」或 `package|plugin scope … space --yes`、`extension move … space --yes` 全部报：
  `Target location already contains extension content: runtime/extensions/space/packages/example.toolpkg`
- 若目标已是真文件（包真的在 space），脚本会拒绝并提示先用 `scope … device --yes` 撤回。

### 7.3 复核配方（改完必跑）

```bash
operit2 extension show package <id>      # 期望 scope: device
operit2 package|plugin scope <id> space --yes   # 期望报 "already contains extension content"（切不过去）
operit2 tool exec <pkg>:<tool> '{}'      # 期望 Success: true（device 下没被误杀）
```

`node --check dist/main.js dist/packages/*.js dist/shared/device_guard.js` 可先离线验语法；
用 `node` 伪造 `ToolPkg.getConfigDir` 返回 space/device 两种路径，可直接单测锁行为（已实测：space→false+blocked，device→true）。

### 7.4 局限（别过度承诺）

- UI 的「位置」下拉是宿主通用控件，**无法置灰/隐藏**；能做到的是「一点就报错、切不过去」；
- 占位目录被清理/同步删除后路障失效，发现没了就重跑 7.2；
- 市场/新版覆盖安装会丢掉注入，需重跑 7.1（原版备份留着）。

---

## 八、常见误区

- ❌ "能在我这儿跑，别的节点也该能跑" —— 空间里各节点环境独立，缺权限/缺依赖就直接报错。
- ❌ "共享出去只是备份一份" —— 空间里的包是**会被加载执行**的，不是备份盘。
- ❌ "我在 UI 上关了个开关就行" —— scope 是独立配置，space 目录里的文件还在同步。
- ❌ "撤回本机就干净了" —— 对端节点的副本不会自动消失。
- ❌ "`maxTotalBytes` 限额能防住" —— 那是容量限制，不是作用域限制。
- ❌ "公共包也在 space，所以没事" —— 公共包是内置、各节点一致的；你的本机依赖包放进去就是另一回事。
- ⚠️ 路径每台机器/每次迁移都可能不同，一律 `operit2 storage paths` 现查，别照抄示例里的 identity。
