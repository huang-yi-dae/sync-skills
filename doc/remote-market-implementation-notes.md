# Skill 市场远程功能 — 实现备注

> 本文件记录远程市场功能落地的具体实现约定，便于后续按文档直接编码。

---

## 1. 新增文件

```text
src-tauri/src/market.rs
src-tauri/src/providers/mod.rs
src-tauri/src/providers/github.rs
src-tauri/src/commands/market.rs
src/market/MarketPanel.tsx
src/market/MarketList.tsx
src/market/RemoteSkillList.tsx
src/market/MarketSyncModal.tsx
src/api.ts
src/types.ts
```

内置模板应保持稳定 `id`，便于前端持久化选中状态：

- `anthropic-skills`
- `khazix-skills`

---

## 2. 数据库变更

在 `src-tauri/src/db.rs` 中新增 markets / remote_skills 建表语句，并加入现有 `init_schema()`。

SSOT 路径计算建议新增辅助函数：

```rust
pub fn remote_ssot_path(market_id: i64, skill_name: &str) -> Result<PathBuf, String> {
    validate_skill_name(skill_name)?;
    let base = ssot_base()?;
    Ok(base.join("_remote").join(market_id.to_string()).join(skill_name))
}
```

---

## 3. IPC 命名约定

全部新增命令统一使用 snake_case，并放入 `commands::market::*`。

```rust
tauri::generate_handler![
    commands::market::list_markets,
    commands::market::add_market,
    commands::market::update_market,
    commands::market::delete_market,
    commands::market::sync_market_index,
    commands::market::sync_all_market_indices,
    commands::market::list_remote_skills,
    commands::market::download_remote_skill,
    commands::market::sync_remote_skill_to_tools,
    commands::market::check_remote_updates,
    commands::market::get_remote_skill_diff,
];
```

---

## 4. 前端状态约定

```typescript
type MarketTab = "markets" | "skills";
type RemoteTab = "global" | "projects" | "market";
```

`App.tsx` 中：

- `activeTab` 扩展为 `RemoteTab`
- `SkillMarketPanel` 内部维护 `MarketTab`
- 远程操作 loading 状态独立，不与本地 scanning/syncing 混用

---

## 5. 复用现有能力

- 继续使用 `scanner::scan_directory` 做远程仓库索引
- 继续使用 `diff::compute_skill_diff` 生成远程 diff
- 继续使用 `sync::replace_directory` / `symlink_or_copy` 做远程分发
- 继续使用 `UpdatesModal` 风格展示远程更新（可额外封装 `RemoteUpdatesModal`）
