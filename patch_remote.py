from pathlib import Path

def edit(path: str, repls):
    p = Path(path)
    data = p.read_bytes()
    for needle, payload in repls:
        if isinstance(needle, str):
            needle = needle.encode('utf-8')
        if needle not in data:
            raise SystemExit(f'needle not found in {path}: {needle[:80]!r}')
        data = data.replace(needle, payload, 1)
    Path(str(p)).write_text(data.decode("utf-8", "surrogatepass"), encoding="utf-8", newline="")

edit('src-tauri/src/models.rs', [
    (b'''#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct InstallationInfo {
    pub tool_id: i64,
    pub tool_name: String,
    pub status: String,
    pub synced_at: Option<String>,
    pub installation_synced_at: Option<String>,
}

/// Result of a sync operation''',
     b'''#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct InstallationInfo {
    pub tool_id: i64,
    pub tool_name: String,
    pub status: String,
    pub synced_at: Option<String>,
    pub installation_synced_at: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct RemoteInstallation {
    pub id: i64,
    pub remote_skill_id: i64,
    pub skill_name: String,
    pub market_id: i64,
    pub market_title: String,
    pub remote_url: String,
    pub project_id: i64,
    pub scope: String,
    pub installed_at: Option<String>,
}

/// Result of a sync operation''')
])

edit('src-tauri/src/db.rs', [
    (b"use crate::models::{ConflictVersion, ConflictView, InstallationInfo, Project, Skill, SkillView, SyncLog, Tool};",
     b"use crate::models::{ConflictVersion, ConflictView, InstallationInfo, Project, RemoteInstallation, Skill, SkillView, SyncLog, Tool};")
])

schema_needle = b'''CREATE INDEX IF NOT EXISTS idx_remote_skills_installed ON remote_skills(is_installed);'''
schema_payload = schema_needle + b'''

    CREATE TABLE IF NOT EXISTS remote_installations (
        id                INTEGER PRIMARY KEY,
        remote_skill_id   INTEGER NOT NULL,
        skill_name        TEXT    NOT NULL,
        market_id         INTEGER NOT NULL,
        market_title      TEXT    NOT NULL,
        remote_url        TEXT    NOT NULL,
        project_id        INTEGER NOT NULL,
        scope             TEXT    NOT NULL,
        installed_at      TEXT,
        UNIQUE(remote_skill_id, project_id, scope)
    );'''
edit('src-tauri/src/db.rs', [(schema_needle, schema_payload)])

remote_helpers = b'''
    // ==================== Remote Installations ====================

    pub fn upsert_remote_installation(
        &self,
        remote_skill_id: i64,
        project_id: i64,
        scope: &str,
        installed_at: Option<&str>,
    ) -> Result<crate::models::RemoteInstallation, String> {
        let conn = self.conn.lock().map_err(|e| format!("Lock error: {}", e))?;
        let remote = self
            .list_remote_skills(Some(remote_skill_id))?
            .into_iter()
            .next()
            .ok_or_else(|| format!("Remote skill not found: {}", remote_skill_id))?;
        let market_title = self.get_market_title(remote.market_id)?;
        conn.execute(
            "INSERT INTO remote_installations (remote_skill_id, skill_name, market_id, market_title, remote_url, project_id, scope, installed_at)
             VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8)
             ON CONFLICT(remote_skill_id, project_id, scope) DO UPDATE SET installed_at=excluded.installed_at",
            params![
                remote_skill_id,
                remote.skill_name,
                remote.market_id,
                market_title,
                remote.remote_url,
                project_id,
                scope,
                installed_at,
            ],
        )
        .map_err(|e| format!("Failed to upsert remote installation: {}", e))?;
        let id = conn.last_insert_rowid();
        Ok(crate::models::RemoteInstallation {
            id,
            remote_skill_id,
            skill_name: remote.skill_name,
            market_id: remote.market_id,
            market_title,
            remote_url: remote.remote_url,
            project_id,
            scope: scope.to_string(),
            installed_at: installed_at.map(|s| s.to_string()),
        })
    }

    pub fn delete_remote_installation(
        &self,
        remote_skill_id: i64,
        project_id: i64,
        scope: &str,
    ) -> Result<(), String> {
        let conn = self.conn.lock().map_err(|e| format!("Lock error: {}", e))?;
        conn.execute(
            "DELETE FROM remote_installations WHERE remote_skill_id=?1 AND project_id=?2 AND scope=?3",
            params![remote_skill_id, project_id, scope],
        )
        .map_err(|e| format!("Failed to delete remote installation: {}", e))?;
        Ok(())
    }

    pub fn list_remote_installations(
        &self,
        project_id: Option<i64>,
        market_id: Option<i64>,
    ) -> Result<Vec<crate::models::RemoteInstallation>, String> {
        let conn = self.conn.lock().map_err(|e| format!("Lock error: {}", e))?;
        let mut stmt = if project_id.is_some() && market_id.is_some() {
            conn.prepare("SELECT id, remote_skill_id, skill_name, market_id, market_title, remote_url, project_id, scope, installed_at FROM remote_installations WHERE project_id=?1 AND market_id=?2 ORDER BY skill_name, scope")
                .map_err(|e| format!("Prepare error: {}", e))?
        } else if project_id.is_some() {
            conn.prepare("SELECT id, remote_skill_id, skill_name, market_id, market_title, remote_url, project_id, scope, installed_at FROM remote_installations WHERE project_id=?1 ORDER BY skill_name, scope")
                .map_err(|e| format!("Prepare error: {}", e))?
        } else if market_id.is_some() {
            conn.prepare("SELECT id, remote_skill_id, skill_name, market_id, market_title, remote_url, project_id, scope, installed_at FROM remote_installations WHERE market_id=?1 ORDER BY skill_name, scope")
                .map_err(|e| format!("Prepare error: {}", e))?
        } else {
            conn.prepare("SELECT id, remote_skill_id, skill_name, market_id, market_title, remote_url, project_id, scope, installed_at FROM remote_installations ORDER BY skill_name, scope")
                .map_err(|e| format!("Prepare error: {}", e))?
        };
        let rows = match (project_id, market_id) {
            (Some(pid), Some(mid)) => stmt.query_map(params![pid, mid], map_fn_remote_install()).map_err(|e| format!("Query error: {}", e))?,
            (Some(pid), None) => stmt.query_map(params![pid], map_fn_remote_install()).map_err(|e| format!("Query error: {}", e))?,
            (None, Some(mid)) => stmt.query_map(params![mid], map_fn_remote_install()).map_err(|e| format!("Query error: {}", e))?,
            (None, None) => stmt.query_map([], map_fn_remote_install()).map_err(|e| format!("Query error: {}", e))?,
        };
        let mut out = Vec::new();
        for row in rows { out.push(row.map_err(|e| format!("Row error: {}", e))?); }
        Ok(out)
    }

    pub fn get_remote_installations_for_skill(
        &self,
        remote_skill_id: i64,
    ) -> Result<Vec<crate::models::RemoteInstallation>, String> {
        let conn = self.conn.lock().map_err(|e| format!("Lock error: {}", e))?;
        let mut stmt = conn
            .prepare("SELECT id, remote_skill_id, skill_name, market_id, market_title, remote_url, project_id, scope, installed_at FROM remote_installations WHERE remote_skill_id=?1 ORDER BY project_id, scope")
            .map_err(|e| format!("Prepare error: {}", e))?;
        let rows = stmt.query_map(params![remote_skill_id], map_fn_remote_install()).map_err(|e| format!("Query error: {}", e))?;
        let mut out = Vec::new();
        for row in rows { out.push(row.map_err(|e| format!("Row error: {}", e))?); }
        Ok(out)
    }

    pub fn get_market_title(&self, market_id: i64) -> Result<String, String> {
        let conn = self.conn.lock().map_err(|e| format!("Lock error: {}", e))?;
        conn.query_row("SELECT COALESCE(owner || '/' || name, '') FROM markets WHERE id=?1", params![market_id], |row| row.get(0))
            .map_err(|e| format!("Failed to resolve market title: {}", e))
    }
'''
edit('src-tauri/src/db.rs', [(b'pub fn get_tool_name(&self, tool_id: i64) -> Result<String, String> {', remote_helpers + b'pub fn get_tool_name(&self, tool_id: i64) -> Result<String, String> {')])

end_needle = b'''        Ok(())
    }
}
'''
end_payload = end_needle + b'''

fn map_fn_remote_install() -> fn(&rusqlite::Row) -> Result<crate::models::RemoteInstallation, rusqlite::Error> {
    |row| {
        Ok(crate::models::RemoteInstallation {
            id: row.get(0)?,
            remote_skill_id: row.get(1)?,
            skill_name: row.get(2)?,
            market_id: row.get(3)?,
            market_title: row.get(4)?,
            remote_url: row.get(5)?,
            project_id: row.get(6)?,
            scope: row.get(7)?,
            installed_at: row.get(8)?,
        })
    }
}
'''
edit('src-tauri/src/db.rs', [(end_needle, end_payload)])

Path('src-tauri/src/commands/remote_skills.rs').write_bytes(b'''// Copyright (c) 2026 Skill Manager Contributors\n// SPDX-License-Identifier: AGPL-3.0-only\n\nuse crate::db::Database;\nuse crate::lock::LockManager;\nuse crate::models::RemoteInstallation;\nuse crate::sync;\nuse std::path::PathBuf;\nuse tauri::State;\nuse tokio::task;\n\nfn now_str() -> String {\n    chrono::Utc::now().to_rfc3339()\n}\n\n#[tauri::command]\npub fn list_remote_installations(\n    db: State<crate::DbState>,\n    project_id: Option<i64>,\n    market_id: Option<i64>,\n) -> Result<Vec<RemoteInstallation>, String> {\n    db.list_remote_installations(project_id, market_id)\n}\n\n#[tauri::command]\npub async fn toggle_remote_installation(\n    db: State<'_, crate::DbState>,\n    locks: State<'_, LockState>,\n    remote_skill_id: i64,\n    project_id: i64,\n    scope: String,\n    active: bool,\n) -> Result<RemoteInstallation, String> {\n    let db = db.inner().clone();\n    let locks = locks.inner().clone();\n\n    task::spawn_blocking(move || -> Result<RemoteInstallation, String> {\n        if active {\n            let inst = db.upsert_remote_installation(remote_skill_id, project_id, &scope, Some(&now_str()))?;\n            let _lock = locks.acquire_blocking(project_id, &inst.skill_name);\n            sync_remote_skill_to_tools_locked(&db, remote_skill_id, project_id)?;\n            Ok(inst)\n        } else {\n            db.delete_remote_installation(remote_skill_id, project_id, &scope)?;\n            let remote = db\n                .list_remote_skills(Some(remote_skill_id))?\n                .into_iter()\n                .next()\n                .ok_or_else(|| format!(\"Remote skill not found: {}\", remote_skill_id))?;\n            remove_remote_skill_tool_copies(&db, &remote, project_id)?;\n            Ok(db\n                .get_remote_installations_for_skill(remote_skill_id)?\n                .into_iter()\n                .find(|inst| inst.project_id == project_id && inst.scope == scope)\n                .ok_or_else(|| format!(\"Remote installation not found after toggle\"))?)\n        }\n    })\n    .await\n    .map_err(|e| format!(\"Task join error: {}\", e))\n}\n\n#[tauri::command]\npub async fn sync_remote_installation(\n    db: State<'_, crate::DbState>,\n    locks: State<'_, LockState>,\n    remote_skill_id: i64,\n    project_id: i64,\n) -> Result<crate::models::SyncResult, String> {\n    let db = db.inner().clone();\n    let locks = locks.inner().clone();\n\n    task::spawn_blocking(move || sync_remote_skill_to_tools_locked(&db, remote_skill_id, project_id))\n        .await\n        .map_err(|e| format!(\"Task join error: {}\", e))\n}\n\n#[tauri::command]\npub async fn sync_remote_installations(\n    db: State<'_, crate::DbState>,\n    locks: State<'_, LockState>,\n    project_id: Option<i64>,\n    market_id: Option<i64>,\n) -> Result<crate::models::SyncResult, String> {\n    let db = db.inner().clone();\n    let locks = locks.inner().clone();\n\n    task::spawn_blocking(move || -> Result<crate::models::SyncResult, String> {\n        let installations = db.list_remote_installations(project_id, market_id)?;\n        if installations.is_empty() {\n            return Ok(crate::models::SyncResult {\n                skill_id: 0,\n                skill_name: \"\".to_string(),\n                synced_to: 0,\n                errors: Vec::new(),\n            });\n        }\n        let mut total_synced = 0usize;\n        let mut errors = Vec::new();\n        let mut last_name = String::new();\n        for inst in installations {\n            match sync_remote_skill_to_tools_locked(&db, inst.remote_skill_id, inst.project_id) {\n                Ok(result) => {\n                    total_synced = total_synced.saturating_add(result.synced_to);\n                    errors.extend(result.errors);\n                    last_name = result.skill_name;\n                }\n                Err(err) => errors.push(err),\n            }\n        }\n        Ok(crate::models::SyncResult {\n            skill_id: 0,\n            skill_name: last_name,\n            synced_to: total_synced,\n            errors,\n        })\n    })\n    .await\n    .map_err(|e| format!(\"Task join error: {}\", e))\n}\n\nfn sync_remote_skill_to_tools_locked(\n    db: &Database,\n    remote_skill_id: i64,\n    project_id: i64,\n) -> Result<crate::models::SyncResult, String> {\n    let remote = db\n        .list_remote_skills(Some(remote_skill_id))?\n        .into_iter()\n        .next()\n        .ok_or_else(|| format!(\"Remote skill not found: {}\", remote_skill_id))?\n    ;\n    let skill_name = remote.skill_name.clone();\n    let _lock = locks.acquire_blocking(project_id, &skill_name);\n\n    if !remote.is_installed {\n        return Err(\"Remote skill is not downloaded to remote SSOT\".into());\n    }\n    let ssot = PathBuf::from(&remote.ssot_path);\n    if !ssot.exists() || !ssot.join(\"SKILL.md\").exists() {\n        return Err(format!(\"Remote SSOT missing: {}\", remote.ssot_path));\n    }\n\n    sync::ensure_ssot_dir()?;\n    let ssot_target = sync::ssot_path(&skill_name, project_id)?;\n    if &ssot_target != &ssot {\n        if ssot_target.exists() {\n            sync::replace_directory(&ssot, &ssot_target)?;\n        } else {\n            sync::copy_directory(&ssot, &ssot_target)?;\n        }\n    }\n    sync::create_remote_marker(&ssot_target)?;\n\n    let tool_paths = db.get_tool_paths()?;\n    let mut synced_to = 0usize;\n    let mut errors = Vec::new();\n\n    for (tool_id, global_path, _project_rel_path) in &tool_paths {\n        let expanded = match crate::scanner::expand_path(global_path) {\n            Ok(path) => path,\n            Err(err) => {\n                errors.push(format!(\"Path expand failed for tool {}: {}\", tool_id, err));\n                continue;\n            }\n        };\n        let target_dir = expanded.join(&skill_name);\n        let result = if target_dir.exists() {\n            sync::replace_directory(&ssot_target, &target_dir)\n        } else {\n            sync::copy_directory(&ssot_target, &target_dir)\n        };\n        match result {\n            Ok(()) => synced_to += 1,\n            Err(err) => errors.push(format!(\"Tool {}: {}\", tool_id, err)),\n        }\n    }\n\n    if synced_to > 0 || ssot_target.exists() {\n        if let Ok(new_content_hash) = crate::hash::compute_content_hash(&ssot_target) {\n            let skill_md = ssot_target.join(\"SKILL.md\");\n            let new_core_hash = crate::hash::compute_core_hash(&skill_md).unwrap_or_default();\n            if let Ok(skill) = db.get_skill_by_name_and_project(&skill_name, project_id) {\n                let _ = db.update_skill_hashes(skill.id, &new_content_hash, &new_core_hash);\n                let _ = db.update_skill_source_path(skill.id, &ssot_target.to_string_lossy().to_string());\n            } else {\n                let _ = db.upsert_skill(&skill_name, None, &ssot_target.to_string_lossy().to_string(), &new_content_hash, &new_core_hash, project_id);\n            }\n        }\n    }\n\n    Ok(crate::models::SyncResult { skill_id: remote.id, skill_name, synced_to, errors })\n}\n\nfn remove_remote_skill_tool_copies(\n    db: &Database,\n    remote: &crate::market::RemoteSkill,\n    project_id: i64,\n) -> Result<(), String> {\n    if !remote.is_installed {\n        return Ok(());\n    }\n    let ssot = PathBuf::from(&remote.ssot_path);\n    if !ssot.exists() || !ssot.join(\"SKILL.md\").exists() {\n        return Ok(());\n    }\n\n    let tool_paths = db.get_tool_paths()?;\n    for (_tool_id, global_path, _project_rel_path) in &tool_paths {\n        let expanded = match crate::scanner::expand_path(global_path) {\n            Ok(path) => path,\n            Err(_) => continue,\n        };\n        let target_dir = expanded.join(&remote.skill_name);\n        if target_dir.exists() {\n            let _ = sync::remove_installed_skill(&target_dir);\n        }\n    }\n    Ok(())\n}\n'''))

edit('src-tauri/src/commands/mod.rs', [
    (b'pub mod syncing;\npub mod tools;\npub mod updater;\n', b'pub mod remote_skills;\npub mod syncing;\npub mod tools;\npub mod updater;\n')
])

edit('src-tauri/src/lib.rs', [
    (b'use crate::market::MarketSyncResult;\nuse crate::models::SyncResult;\nuse crate::{hash, sync, DbState, LockState};\n',
     b'use crate::market::MarketSyncResult;\nuse crate::models::{RemoteInstallation, SyncResult};\nuse crate::{hash, sync, DbState, LockState};\n'),
    (b'            commands::market::check_remote_updates,\n            commands::market::get_remote_skill_diff,\n        ])\n',
     b'            commands::market::check_remote_updates,\n            commands::market::get_remote_skill_diff,\n            // Remote skill installations\n            commands::remote_skills::list_remote_installations,\n            commands::remote_skills::toggle_remote_installation,\n            commands::remote_skills::sync_remote_installation,\n            commands::remote_skills::sync_remote_installations,\n        ])\n')
])

edit('src/api.ts', [
    (b'  Market, MarketTemplate, RemoteSkill, RemoteSkillUpdate, MarketSyncResult,\n} from "./types";',
     b'  Market, MarketTemplate, RemoteInstallation, RemoteSkill, RemoteSkillUpdate, MarketSyncResult,\n} from "./types";'),
    (b'export const getRemoteSkillDiff = (remoteSkillId: number) =>\n  invoke<SkillDiff>("get_remote_skill_diff", { remoteSkillId });\n',
     b'''export const getRemoteSkillDiff = (remoteSkillId: number) =>
  invoke<SkillDiff>("get_remote_skill_diff", { remoteSkillId });

// ==================== Remote Installations ====================

export const listRemoteInstallations = (projectId?: number | null, marketId?: number | null) =>
  invoke<RemoteInstallation[]>("list_remote_installations", {
    projectId: projectId ?? null,
    marketId: marketId ?? null,
  });

export const toggleRemoteInstallation = (remoteSkillId: number, projectId: number, scope: string, active: boolean) =>
  invoke<RemoteInstallation>("toggle_remote_installation", { remoteSkillId, projectId, scope, active });

export const syncRemoteInstallation = (remoteSkillId: number, projectId: number) =>
  invoke<SyncResult>("sync_remote_installation", { remoteSkillId, projectId });

export const syncRemoteInstallations = (projectId?: number | null, marketId?: number | null) =>
  invoke<SyncResult>("sync_remote_installations", { projectId: projectId ?? null, marketId: marketId ?? null });

export const syncRemoteSkillToTools = (remoteSkillId: number, projectId?: number | null) =>
  invoke<SyncResult>("sync_remote_skill_to_tools", { remoteSkillId, projectId: projectId ?? null });
''')
])

edit('src/types.ts', [
    (b'// ==================== Skill Market (Remote Repositories) ====================\n\nexport interface MarketTemplate {\n',
     b'// ==================== Skill Market (Remote Repositories) ====================\n\nexport interface RemoteInstallation {\n  id: number;\n  remoteSkillId: number;\n  skillName: string;\n  marketId: number;\n  marketTitle: string;\n  remoteUrl: string;\n  projectId: number;\n  scope: \"global\" | string;\n  installedAt: string | null;\n}\n\nexport interface MarketTemplate {\n')
])

edit('src/i18n.ts', [
    (b'    allTools: "所有工具",\n    unsyncedOnly: "未同步",\n',
     b'    allTools: "所有工具",\n    unsyncedOnly: "未同步",\n    filterByMarket: "按市场筛选",\n    allMarkets: "所有市场",\n    remoteManagement: "远程技能管理",\n    remoteScope: "范围",\n    remoteScopeGlobal: "全局",\n    remoteScopeProject: "项目",\n    remoteInstall: "安装到本地",\n    remoteUninstall: "卸载",\n    remoteInstalledHere: "已安装",\n    remoteNotInstalledHere: "未安装",\n    syncRemoteSkillToTools: "同步远程技能到工具",\n    remoteSyncAll: "全部同步",\n    remoteSyncComplete: "远程技能同步完成",\n'),
    (b'    allTools: "All tools",\n    unsyncedOnly: "Unsynced",\n',
     b'    allTools: "All tools",\n    unsyncedOnly: "Unsynced",\n    filterByMarket: "Filter by market",\n    allMarkets: "All markets",\n    remoteManagement: "Remote Skill Management",\n    remoteScope: "Scope",\n    remoteScopeGlobal: "Global",\n    remoteScopeProject: "Project",\n    remoteInstall: "Install locally",\n    remoteUninstall: "Uninstall",\n    remoteInstalledHere: "Installed",\n    remoteNotInstalledHere: "Not installed",\n    syncRemoteSkillToTools: "Sync remote skill to tools",\n    remoteSyncAll: "Sync All",\n    remoteSyncComplete: "Remote skill sync complete",\n')
])
