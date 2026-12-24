---
name: 禁止插件脚本共享到空间
description: 让 Operit2 的插件与脚本只在本机运行，别被同步到设备空间，避免其他节点因缺依赖、版本冲突或重复加载而报错、崩溃、禁止插件脚本同步。覆盖扩展作用域(device/space/builtin)、被空间订阅的工作区与对话产出区，以及撤回、复核与防再犯。
---

# 禁止插件脚本共享到空间（Keep Plugins & Scripts Local）

> 目标很简单：**我的插件、脚本只在我这台机器上跑，别跑到空间里被别的节点加载。**
> 不是什么保密要求，是工程问题——共享出去大概率让别的节点报错或崩溃，也让自己的插件被覆盖。

---

## 一、什么时候用

- 用户要求"别把插件/脚本共享到空间""不要同步给别人"；
- 刚写/刚装了一个插件或脚本，想确认它没有跑到空间里；
- 发现某台设备上冒出了不该出现的插件/脚本；
- 要把已经进空间的插件撤回本机。

---

## 二、为什么不能共享（先讲清原因，别渲染成"泄密"）

设备空间会把标记为 `space` 的扩展**原样同步给空间里的所有节点**。每个节点的环境其实是独立的：

- 别的节点缺依赖/缺权限/缺插件数据，加载你的包 → 报错、插件崩溃；
- 包名、id 相同但版本不同 → 互相覆盖，两个节点行为不一致；
- 脚本常写死本机路径、包名、设备能力，到别的节点跑必然失败；
- 你的插件被同步过去后再被对方改动，你这边也可能被反向覆盖；
- 公共包（内置的 goal_mode / plan_mode 之类）共享是正常的，**自己的插件脚本不该掺进去**。

所以：**自己的插件/脚本一律留在 `device` 作用域，空间里只放大家都该有的公共包。**

---

## 三、"共享到空间"只有三条通道（都是实测事实）

### 通道 A：扩展的 scope（主要通道）

| scope | 含义 | 结论 |
|-------|------|------|
| `device` | 仅本机 | ✅ 就是要这个 |
| `space` | 随设备空间同步到所有节点 | ❌ 会跑到别的机器上 |
| `builtin` | 随软件内置，只读 | 无影响 |

- 插件脚本本体在 `<data-root>/extensions/device/packages/`：单文件插件 `xxx.js`，插件包 `xxx.toolpkg`。
- 切到空间的命令就是**共享操作**：`operit2 <package|plugin|skill|mcp> scope <id> space --yes`。
- 实体会落到 `<data-root>/extensions/space/{packages,plugins,skills,records}`，另有 `extensions/space/plugins/configs/<pluginId>/` 会跟着同步。
- 数据根用 `operit2 storage paths` 现查（带 `identity-...`，别写死）。

### 通道 B：被空间订阅的工作区

`<data-root>/sync/workspace_subscriptions.json`、`sync/workspace_inventory.json` 里列出的目录会同步。
把 `.toolpkg` / `.js` / 项目目录放在这些工作区里，等同于共享。

### 通道 C：对话产出区（chat_outputs）

每个产出目录有 `.operit/sync.json`，字段是 `ignoreFiles` / `exclude` / `maxFileBytes` / `maxTotalBytes`——它主要是**容量过滤**，不是"只限本机"的开关。往产出区放脚本，就是往同步区放脚本。

---

## 四、流程

### 1）先看现状（只读，不改）

```text
operit2 extension list                  # 第三列就是 scope
operit2 extension list --scope space    # 重点：现在谁在空间里
operit2 extension show package <id>     # scope + Source: 来源文件
operit2 storage paths                   # 现查数据根
operit2 workspace list                  # 有没有被空间订阅的工作区
```

再落盘核对一眼（列表可能滞后）：

```text
<data-root>/extensions/space/packages/     # 有你的 .toolpkg 就是共享了
<data-root>/extensions/space/plugins/configs/<pluginId>/
<data-root>/extensions/space/skills/
<data-root>/sync/workspace_subscriptions.json
```

### 2）把不该共享的收回本机（先让用户确认）

```text
operit2 package scope <id> device --yes
operit2 plugin  scope <id> device --yes
operit2 skill   scope <id> device --yes
operit2 mcp     scope <id> device --yes
```

复核：`operit2 extension list --scope space` 里不该再有你的东西；`extension show` 应为 `scope: device`。
搬移后如果 `extensions/space/` 里还有残留文件，手工删掉（删前确认一次）。

**注意**：撤回只影响本机身份。其他节点上已经同步过去的副本，必须到那台机器上重复同样的检查和撤回。

### 3）防再犯

1. 新写/新装插件后立刻 `operit2 extension show package <id>` 确认是 `device`，别顺手切 `space`。
2. 写脚本别放在对话产出区、也别放在被空间订阅的工作区；草稿留在未绑定空间的本地目录，交付只把文档或打好的 `.toolpkg` 拿出去。
3. 想让别的节点也能用，就明确确认："要不要把 X 共享到空间？"——`space` 是显式操作。
4. 交付给别人用：给打好的 `.toolpkg` 单文件，别同步整个源码目录。
5. 产出区若确实必须放文件，可在 `.operit/sync.json` 的 `exclude` 里追加 `*.js`、`*.toolpkg`（保留原有 `ignoreFiles`/`exclude` 字段，改后确认同步清单里不再出现这些文件）。

### 4）用远程 MT MCP 快速核对/改文件（可选）

1. `mt_file_get_access_policy` 看 Home 和读写规则；
2. `mt_file_list` 看 `Download/operit2/identities/<identity>/extensions/space/...` 有没有自己的包；
3. `mt_file_search_text` 在 `.../extensions`、`.../sync` 下搜文件名或 `"scope"`；
4. 改 `SKILL.md`、`records/skill-*.json`、`.operit/sync.json` 前先 `mt_file_read_text` 拿 `targetVersion`，改完用 `mt_file_edit_text` 并再读一次确认。
   注意：MCP 只能动 Home（`/storage/emulated/0`）内的实体路径，逻辑路径 `/operitapp/...` 要用 `operit2 storage paths` 对照映射。

### 5）交付时说清三件事

1. 空间里原本有什么；
2. 改了哪些（命令/文件）；
3. 复核结果 + 哪些需要到别的节点上处理。

---

## 五、自查清单

- [ ] `operit2 extension list --scope space` 里没有自己的插件/脚本/技能书；
- [ ] `extensions/space/{packages,plugins,skills}` 磁盘上确实没有对应文件；
- [ ] 目标扩展 `extension show` 是 `scope: device`；
- [ ] 源码没落在被空间订阅的工作区或对话产出区；
- [ ] 已提醒：其他节点上的副本要单独撤回；
- [ ] 涉及 moving/deleting/切 scope，用户已确认。

---

## 六、常见误区

- ❌ "我在 UI 上关了个开关就行" —— scope 是独立配置，空间目录里的文件还在，还在同步。
- ❌ "撤回本机就干净了" —— 对端节点上的副本不会自动消失。
- ❌ "`maxTotalBytes` 限额能防住" —— 那是容量限制，不是作用域。
- ❌ "公共包也在 space，所以没事" —— 公共包是随软件内置的；你自己的包放进去就是另一回事。
- ❌ "反正就是备份一下" —— 空间不是备份盘，是**会被别的节点加载执行**的同步目录。
- ⚠️ 路径每台机器/每次迁移都可能不同，一律用 `operit2 storage paths` 现查，不要照抄示例里的 identity。
