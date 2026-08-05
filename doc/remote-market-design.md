# Skill 市场（远程仓库）功能设计

> 本设计建立在现有 Tauri v2 + React + SQLite 架构之上，新增远程市场能力，并确保之前本地修复过的问题不会在远程流程中重现。

---

## 1. 目标与原则

### 1.1 目标

在现有“全局 / 项目”之外，新增独立的 **Skill 市场** 一级 Tab，用于：

- 选定远程市场并同步市场索引
- 执行“全部扫描”和“检查更新”
- 将远程 Skill 下载到独立远程 SSOT，再单向分发到各工具目录

### 1.2 核心原则

- **本地与远程 SSOT 隔离**：本地 Skill 与远程 Skill 不共享 SSOT 目录。
- **同步方向隔离**：
  - 本地：支持 工具 <-> SSOT(local)
  - 远程：仅支持 SSOT(remote) -> 工具目录，禁止反向回写远程 SSOT
- **命名与域隔离**：远程 Skill 使用独立 identity 域，避免同名覆盖。

---

## 2. 界面设计

### 2.1 一级入口

顶部 Tab 增加：

- `[ 全局 ]`
- `[ 项目 ]`
- `[ Skill 市场 ]`

`Skill 市场` 作为全局视角下独立 Tab，不混入项目级范围，避免一开始就引入项目级远程 SSOT 的复杂度。

### 2.2 二级子 Tab

进入 `Skill 市场` 后，拆成两个子视图：

- `[ 市场 ]`：远程市场选择、配置、同步索引
- `[ 技能 ]`：远程技能浏览、扫描、检查更新、下载到 SSOT、同步到工具

对应你提出的“一个是选择，一个是操作”。

默认内置公开模板：

- `Anthropic Skills`（`anthropics/skills`，标准广场）
- `Khazix Skills`（`KKKKhazix/khazix-skills`，非标准广场）

内置广场会标记为 `builtin`，允许禁用/同步，但不会被当作普通自定义市场删除；删除后可从模板重新添加。

### 2.3 [ 市场 ] 视图

展示市场列表，每个市场包含：

- provider / owner / repo / branch
- 启用 / 禁用
- 最后索引时间
- 最后检查时间

支持操作：

- 新增市场
- 编辑市场
- 删除市场
- **同步市场索引**
- **全部同步索引**

### 2.4 [ 技能 ] 视图

展示远程技能列表，复用现有列表/卡片样式，但增加远程专属信息：

- 技能名称、描述
- 来源市场
- 远程地址
- 远程 SSOT 路径
- 安装状态（未安装 / 已安装 / 有更新）

支持操作：

- 全量扫描
- 检查更新
- 下载到 SSOT
- 同步到工具
- 查看差异（复用现有 diff）

明确禁用远程技能页面的本地能力：

- 不显示“编辑 SKILL.md”
- 不显示反向同步
- 不显示本地双向相关控件

---

## 3. 数据模型

### 3.1 markets

```sql
CREATE TABLE IF NOT EXISTS markets (
    id               INTEGER PRIMARY KEY,
    provider         TEXT    NOT NULL,
    owner            TEXT    NOT NULL,
    name             TEXT    NOT NULL,
    branch           TEXT    NOT NULL DEFAULT 'main',
    enabled          INTEGER NOT NULL DEFAULT 1,
    last_indexed_at  TEXT,
    last_checked_at  TEXT,
    created_at       TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at       TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE(provider, owner, name, branch)
);
```

### 3.2 remote_skills

```sql
CREATE TABLE IF NOT EXISTS remote_skills (
    id                    INTEGER PRIMARY KEY,
    market_id             INTEGER NOT NULL REFERENCES markets(id) ON DELETE CASCADE,
    skill_name            TEXT    NOT NULL,
    description           TEXT,
    remote_url            TEXT    NOT NULL,
    ssot_path             TEXT    NOT NULL,
    remote_content_hash   TEXT    NOT NULL,
    remote_core_hash      TEXT    NOT NULL,
    is_installed          INTEGER NOT NULL DEFAULT 0,
    installed_at          TEXT,
    created_at            TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at            TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE(market_id, skill_name)
);
```

### 3.3 SSOT 路径规则

- 本地全局：`~/.agents/skill-manager/ssot/<skill_name>/`
- 本地项目：`~/.agents/skill-manager/ssot/_p<project_id>/<skill_name>/`
- 远程：`~/.agents/skill-manager/ssot/_remote/<market_id>/<skill_name>/`

---

## 4. 后端设计

### 4.1 目录结构

```text
src-tauri/src/
  market.rs
  providers/
    mod.rs
    github.rs
  commands/
    market.rs
```

### 4.2 Provider 抽象

```rust
pub trait RemoteProvider {
    fn name(&self) -> &str;
    fn fetch_index(&self, market: &Market) -> Result<Vec<RemoteSkillMeta>, String>;
    fn download_skill(&self, market: &Market, skill: &RemoteSkillMeta) -> Result<PathBuf, String>;
}
```

GitHub 实现：

- 优先 `<branch>.zip`
- 回退 `main.zip`
- 再回退 `master.zip`
- 下载到 `~/.agents/skill-manager/market-cache/<market_id>/repo.zip`
- 解压后用现有 `scanner::scan_directory` 递归索引 SKILL.md

### 4.3 核心 IPC 命令

| 命令 | 说明 |
| --- | --- |
| `list_markets` | 获取市场列表 |
| `add_market` | 新增市场 |
| `update_market` | 编辑市场 |
| `delete_market` | 删除市场 |
| `sync_market_index` | 同步单个市场索引 |
| `sync_all_market_indices` | 同步所有启用市场 |
| `list_remote_skills` | 获取远程技能列表 |
| `download_remote_skill` | 下载到远程 SSOT |
| `sync_remote_skill_to_tools` | 从远程 SSOT 推送到工具 |
| `check_remote_updates` | 检查远程更新 |
| `get_remote_skill_diff` | 获取远程技能 diff |

---

## 5. 核心流程

### 5.1 同步市场索引

1. 前端选择市场，点击“同步市场索引”
2. 后端调用 `provider.fetch_index(market)`
3. 下载仓库 ZIP 并递归扫描
4. upsert 到 `remote_skills`
5. 更新 `markets.last_indexed_at`
6. 返回扫描结果

### 5.2 全部扫描

1. 前端点击“全部扫描”
2. 后端遍历所有启用市场并同步索引
3. 对每个远程技能比较远程 hash 与本地远程 SSOT hash
4. 一次性返回完整更新清单
5. 前端展示扫描结果

### 5.3 检查更新

1. 前端点击“检查更新”
2. 后端全量收集所有已安装远程技能差异
3. 不做 early return，统一返回 `Vec<RemoteUpdate>`
4. 前端展示 diff 与操作入口

### 5.4 下载到 SSOT

1. 用户选择远程技能并点击“下载到 SSOT”
2. 后端从 market cache 复制到 `ssot/_remote/<market_id>/<skill_name>/`
3. 写入 `remote.md` 标记，表示禁止反向同步
4. 更新 `remote_skills.is_installed = 1`
5. 可根据设置决定是否自动触发“同步到工具”

### 5.5 同步到工具

1. 用户点击“同步到工具”
2. 后端从远程 SSOT 复制到工具目录
3. 更新安装时间与 sync_logs
4. 远程技能不允许反向同步到远程 SSOT

---

## 6. 与本地问题的隔离验证

| 本地历史问题 | 远程设计规避 |
| --- | --- |
| P0-1 检索不全 | 远程索引复用 `scanner::scan_directory`，不做截断 |
| P0-2 项目级路径混用 | 远程 Skill 只有远程 URL 与远程 SSOT 路径，UI 显式标注 |
| P0-3 逐项检测循环 | `check_remote_updates` 全量采集后统一返回 |
| P1-1 同名覆盖 | 远程 SSOT 固定使用 `_remote/<market_id>/<skill_name>/` |
| P1-2 整篇 diff 误判 | 复用现有 `diff::compute_skill_diff` 的 LCS diff |
| P2-1 diff 窗口偏小 | 复用现有弹窗能力，保留放大/全屏能力 |
| P2-2 无左右分栏 | 继续复用“左 SSOT / 右 当前”双栏 diff |
| P2-3 差异无总览 | 远程场景按 `market_id` 分组，统一展示 |

---

## 7. 前端状态与组件

### 7.1 顶层状态

- `Tab` 扩展为 `"global" | "projects" | "market"`
- `SkillMarketPanel` 作为 `Skill 市场` 主容器
- `MarketList` 管理市场 CRUD
- `RemoteSkillList` / `RemoteSkillCard` 展示技能
- `MarketSyncModal` 展示扫描结果，复用现有 modal 风格

### 7.2 API 扩展

`src/api.ts` 新增 market/remote skill wrapper，保持与现有命令分层一致。

---

## 8. 实施里程碑

| 阶段 | 内容 | 预估 |
| --- | --- | --- |
| R1 | DB 迁移、GitHub provider、市场 CRUD、基础 UI | 1-2 天 |
| R2 | 远程技能列表、下载到远程 SSOT、安装状态 | 1-2 天 |
| R3 | 检查更新、diff、远程 SSOT -> 工具同步、禁用反向同步 | 1 天 |
| R4 | 全量扫描、错误处理、边界 case、回归验证 | 0.5-1 天 |
