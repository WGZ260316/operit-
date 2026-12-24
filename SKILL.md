---
name: 禁止插件脚本共享到空间
description: 保护 Operit2 插件、脚本与核心代码不被共享到设备空间的技能书。当用户说"别把我的插件/脚本共享到空间""核心代码不要同步出去""把共享出去的插件撤回来""检查有没有代码被共享""禁止插件脚本同步"时使用。覆盖扩展作用域(device/space/builtin)、空间同步工作区与对话产出区、把已进空间的插件脚本撤回本机、防止再次误共享、误共享审计与验收。
---

# 禁止插件脚本共享到空间（Keep Plugin/Script Code Device-Only）

> 目标：**插件、脚本、包的核心代码只留在本机（device scope），任何情况下不进入「设备空间」**。
> 可以被共享到空间的，只有**不含源码的文档/说明/接口约定**，并且必须经用户明确同意。
> 本技能所有命令都是"先只读盘点 → 报告清单 → 用户确认 → 才动手改"的顺序。

---

## 一、触发场景

- 用户要求"禁止插件/脚本共享到空间""不要把我的代码同步给别的设备/节点"；
- 用户发现某台设备上出现了只有一个节点才该有的插件/脚本；
- 用户刚装/刚写了一个插件脚本，希望确认它没有被共享；
- 需要清理已经进空间的插件、脚本、技能书。

---

## 二、先搞清楚「共享到空间」的三条路径（事实，不要凭印象）

Operit2 的"共享到空间"**不是**一个总开关，而是三条独立通道：

### 通道 A：扩展（package / plugin / skill / mcp）的 scope

| scope | 含义 | 是否共享 |
|-------|------|----------|
| `device` | 仅本机身份 | ❌ 不共享（**插件脚本的安全落点**） |
| `space` | 交给设备空间，随空间同步到全部节点/成员 | ✅ **会共享** |
| `builtin` | 随软件内置，只读 | 天然公开，不含用户私有代码 |

物理位置（数据根用 `operit2 storage paths` 现查，**不要写死 identity ID**）：

```
<data-root>/extensions/device/{packages,plugins,skills,mcp}   ← 本机，安全
<data-root>/extensions/space/{packages,plugins,skills,records} ← 已共享，危险
<data-root>/extensions/space/plugins/configs/<pluginId>/      ← 插件配置也会跟着走
```

- **插件脚本本体**就在 `extensions/device/packages/` 里：单文件插件是 `xxx.js`，插件包是 `xxx.toolpkg`（内部仍是 JS/前端代码），`extension show` 的 `Source:` 字段能直接看到来源文件。
- 切换命令：`operit2 <package|plugin|skill|mcp> scope <id> [device|space --yes]`（等同于 `operit2 extension move <kind> <id> <device|space> --yes`）。**`space` 就是共享操作**。
- `extensions/device/records/skill-<sha256(id)>.json`、`package-<sha256>.json` 里记录着 `"scope":"device|space"`，是 scope 的落盘依据。

### 通道 B：工作区（workspace）

- `operit2 workspace list / show`；被空间绑定/订阅的工作区会走同步，
  证据文件：`<data-root>/sync/workspace_subscriptions.json`、`sync/workspace_inventory.json`、
  历史流水 `sync/transactions.sqlite`、`sync/blobs/`。
- 把 `.toolpkg` / `.js` / 项目源码放进"已订阅空间的工作区"，等于间接共享。

### 通道 C：对话产出区（chat_outputs）

- 每个对话产出目录下有 `.operit/sync.json`：`ignoreFiles`（忽略）、`exclude`（排除目录/模式）、`maxFileBytes`、`maxTotalBytes`。
- 产出区里的文件（含"小脚本"）会随会话同步；`maxTotalBytes` 只是限额，**不是保护**。
- `.operit/coding-memory.md` 之类也可能记录代码细节。

> 结论：只关掉某处 UI 开关不算完成；**三条通道都要查**。

---

## 三、三条铁律

1. **核心代码（`*.js` / `*.toolpkg` / 源码目录 / 含密钥的配置）只能出现在 `device` 作用域或未订阅空间的本地目录。**
2. **对外只给"能跑但不能改"的单一产物**（打好包的 `.toolpkg`）或**纯文档**（README/接口说明/使用步骤），不给可读源码文件夹。
3. **任何 `space` / `--yes` / 发布市场 / 删除 操作，必须先列清单让用户确认。** 删除与移动不可逆。

---

## 四、标准流程（SOP）

### Step 0 · 只读盘点（不改任何东西）

```text
operit2 extension list                       # 总表，第三列就是 scope
operit2 extension list --scope space         # ★ 重点：当前到底谁在空间里
operit2 package list / operit2 plugin list / operit2 skill list / operit2 mcp list
operit2 extension show package <id>          # scope + Source: 来源文件
operit2 storage paths                        # 现查 data-root
operit2 workspace list                       # 是否有工作区，是否被空间订阅
```

再加两步"落到磁盘"的核对（不能只信列表）：

```text
<VFS>/<data-root>/extensions/space/packages     # 有 .toolpkg → 已共享
<VFS>/<data-root>/extensions/space/plugins      # configs/ 下按 pluginId 逐个看
<VFS>/<data-root>/extensions/space/skills       # 有目录 → 技能书已共享
<VFS>/<data-root>/extensions/space/records
<VFS>/<data-root>/sync/workspace_subscriptions.json   # 哪些目录会被同步
```

盘点结果按「id / kind / scope / 来源文件」列一张表交给用户。

### Step 1 · 把不该共享的扩展收回本机

对每个命中项（先经用户确认）：

```text
operit2 package scope <id> device --yes
operit2 plugin  scope <id> device --yes
operit2 skill   scope <id> device --yes
operit2 mcp     scope <id> device --yes
```

复核：

```text
operit2 extension list --scope space     # 目标应为空，或只剩"确实可公开"的公共包
operit2 extension show <kind> <id>       # 逐项确认 scope: device，且 Source 仍在 device/packages 下
```

清理残留（命令通常已搬移；目录里还在才手工删，删前再确认一次）：

- `extensions/space/packages/`、`extensions/space/skills/`、`extensions/space/records/` 中属于已撤回 id 的条目；
- `extensions/space/plugins/configs/<pluginId>/`：**只保留非敏感的普通设置**，含 apiKey/token/路径/源码片段的配置删除或改为本机配置；
- 已经同步给**其他节点**的副本，本机命令撤不回来 —— 必须在对端节点重复 Step 0/Step 1，或由用户手动清理。

### Step 2 · 防止再次误共享

1. **新装/新写插件脚本后立刻验证一次**：`operit2 extension show package <id>` 必须是 `device`；不要随手 `scope ... space`。
2. **写代码的地方不要是共享区**：
   - 不要放进对话产出区（那是最容易被同步的地方）；
   - 不要放进被空间订阅的工作区（看 `sync/workspace_subscriptions.json`）；
   - 草稿/中间产物放到本机非共享目录（工作区未绑定空间、或应用私有目录），交付时只把文档搬进产出区。
3. **对话产出区加固 `.operit/sync.json`**：在保留原 `ignoreFiles` / `exclude` 条目的前提下追加源码类模式，例如
   `*.js`、`*.ts`、`*.toolpkg`、`*.py`、`*.sh`、`*.jar`、`src/`、`scripts/`、`plugins/`，
   让规则生效后复核：同步清单/日志不再列出这些文件（不要删 `.gitignore` 与大小限额字段）。
4. **对外交付用打包产物**：`*.toolpkg` 单文件（无 `--debug`/未附源码映射），不给整个源码目录；发布到**插件市场**是另一条外发通道，与空间共享互相独立，发布前单独向用户确认。
5. **本技能书本身**（`SKILL.md`）属于文档，可留 `device`；若放到 `space`/产出区即等于公开，需用户拍板。

### Step 3 · 用远程 MT MCP 快速的查找/编辑（用户偏好此方式）

远程 MT 管理器-MCP 直接读写实体路径，适合定位/批量核对：

1. `mt_file_get_access_policy` —— 先确认 Home 与可读写规则（多为 `/storage/emulated/0`，读写规则可能排除 `Android/data`）。
2. `mt_file_list` —— 列 `Download/operit2/identities/<identity>/extensions/space/...` 看是否还有源码；`recursive=false` 先看一层。
3. `mt_file_search_text` —— `scope` 限定在 `.../extensions/device`, `.../extensions/space`, `.../sync`，搜 `toolpkg|\.js"|"scope"|space`；`mt_file_search_text` / `mt_file_search_bytes` 只看不写。
4. `mt_file_read_text` → `mt_file_edit_text` —— 改 `SKILL.md`、`records/skill-*.json`、`.operit/sync.json` 前必须带 `targetVersion`，编辑完再读一次确认（`mt_file_create_text` 用于新建，已存在会冲突）。
5. `mt_file_stat` 核对大小/时间；`mt_file_copy` / `mt_file_move` 搬家时注意 `overwrite=false` 防覆盖。
6. 说明：MCP 只能动 `/storage/emulated/0`（Home）内的路径；应用私有的 `/operitapp/...` 逻辑路径由操作在 `/sdcard/Download/operit2/identities/<id>/...` 下的实体映射，用 `operit2 storage paths` 对照，别猜。

### Step 4 · 交付报告（三件事必说）

1. **现状**：`space` 里原本有什么（列表）、哪台节点可能已有副本；
2. **已做的改动**：逐条命令/文件改动；
3. **复核结果**：`extension list --scope space` 输出、磁盘目录是否还有源码、还有哪些"必须在对端处理"的事项。

---

## 五、命令/路径速查

| 目的 | 命令 / 路径 |
|------|--------------|
| 总览+scope 列 | `operit2 extension list` |
| 只看空间内扩展 | `operit2 extension list --scope space` |
| 单扩展详情+来源文件 | `operit2 extension show <package\|plugin\|skill\|mcp> <id>` |
| 切回本机（禁止共享） | `operit2 <package\|plugin\|skill\|mcp> scope <id> device --yes` |
| 切到空间（**共享操作**） | `operit2 <package\|plugin\|skill\|mcp> scope <id> space --yes` |
| 数据根映射 | `operit2 storage paths` |
| 本机插件脚本目录 | `<data-root>/extensions/device/packages/` |
| 已共享目录 | `<data-root>/extensions/space/{packages,plugins,skills,records}` |
| 空间同步证据 | `<data-root>/sync/workspace_subscriptions.json`、`workspace_inventory.json` |
| 产出区同步规则 | `<产出目录>/.operit/sync.json` |
| 扩展作用域落盘 | `<data-root>/extensions/device/records/<kind>-<sha256(id)>.json` 中的 `"scope"` |
| 技能书目录 | `operit2 skill dir` → `<data-root>/extensions/device/skills` |

---

## 六、验收清单

- [ ] `operit2 extension list --scope space` 中没有用户的插件/脚本/技能书；
- [ ] `extensions/space/{packages,plugins,skills}` 磁盘上确实没有对应源码或技能书目录；
- [ ] `extensions/space/plugins/configs/` 里没有密钥、路径、源码片段；
- [ ] 目标扩展 `extension show` 为 `scope: device`，`Source:` 指向 `device/packages/`；
- [ ] 没有把 `.js` / `.toolpkg` / 项目源码留在任何被空间订阅的工作区或对话产出区；
- [ ] `.operit/sync.json` 已加源码类排除模式，且原有字段保留、规则经复核生效；
- [ ] 已告知用户：其他节点上已同步的副本需在对端处理；
- [ ] 若涉及删除/移动/发布市场，用户已明确确认。

---

## 七、常见误区

- ❌ **"我关掉同步开关就好了"** —— 扩展 scope 是独立配置；空间目录里的残留文件仍在磁盘并继续被同步。
- ❌ **"撤回本机就干净了"** —— 本机撤回只影响本机身份；对端节点上的副本必须到对端清理。
- ❌ **"用限额就能保护"** —— `maxFileBytes` / `maxTotalBytes` 是容量限制，不是"别同步我的代码"。
- ❌ **"技能书是文档不算代码"** —— 技能书里的私密流程/密钥/内部路径同样是敏感资产，放 `space` 就等于公开。
- ❌ **"共享到空间 = 发布到市场"** —— 两条独立外发通道，各自都要单独确认与清理。
- ❌ **"列表里没有就没事"** —— 必须同时看磁盘目录与 `sync/*.json`，列表可能滞后或省略被禁用项。
- ❌ **"直接删目录最省事"** —— 优先用 `extension`/`scope` 命令走正常流程；手工删除前必须确认，且小心 `records` 与 `moves` 目录。
- ⚠️ 数据根带 `identity-<时间>-<哈希>`，每台/每次迁移都可能不同，**一切路径都从 `operit2 storage paths` 现查**，不要照抄本文档里的示例 ID。
