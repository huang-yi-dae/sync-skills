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
    Path(str(p)).write_text(data.decode('utf-8', 'surrogatepass'), encoding='utf-8', newline='')

if not Path('src-tauri/src/commands/remote_skills.rs').exists():
    Path('src-tauri/src/commands/remote_skills.rs').write_text('', encoding='utf-8')

edit('src-tauri/src/commands/remote_skills.rs', [
    (b'', b'''// Copyright (c) 2026 Skill Manager Contributors
// SPDX-License-Identifier: AGPL-3.0-only

use crate::db::Database;
use crate::lock::LockManager;
use crate::models::RemoteInstallation;
use crate::sync;
use std::path::PathBuf;
use tauri::State;
use tokio::task;

fn now_str() -> String {
    chrono::Utc::now().to_rfc3339()
}

#[tauri::command]
pub fn list_remote_installations(
    db: State<crate::DbState>,
    project_id: Option<i64>,
    market_id: Option<i64>,
) -> Result<Vec<RemoteInstallation>, String> {
    db.list_remote_installations(project_id, market_id)
}

#[tauri::command]
pub async fn toggle_remote_installation(
    db: State<'_, crate::DbState>,
    locks: State<'_, LockState>,
    remote_skill_id: i64,
    project_id: i64,
    scope: String,
    active: bool,
) -> Result<RemoteInstallation, String> {
    let db = db.inner().clone();
    let locks = locks.inner().clone();

    task::spawn_blocking(move || -> Result<RemoteInstallation, String> {
        if active {
            let inst = db.upsert_remote_installation(remote_skill_id, project_id, &scope, Some(&now_str()))?;
            let _lock = locks.acquire_blocking(project_id, &inst.skill_name);
            sync_remote_skill_to_tools_locked(&db, remote_skill_id, project_id)?;
            Ok(inst)
        } else {
            db.delete_remote_installation(remote_skill_id, project_id, &scope)?;
            let remote = db
                .list_remote_skills(Some(remote_skill_id))?
                .into_iter()
                .next()
                .ok_or_else(|| format!("Remote skill not found: {}", remote_skill_id))?;
            remove_remote_skill_tool_copies(&db, &remote, project_id)?;
            Ok(db
                .get_remote_installations_for_skill(remote_skill_id)?
                .into_iter()
                .find(|inst| inst.project_id == project_id && inst.scope == scope)
                .ok_or_else(|| format!("Remote installation not found after toggle"))?)
        }
    })
    .await
    .map_err(|e| format!("Task join error: {}", e))
}

#[tauri::command]
pub async fn sync_remote_installation(
    db: State<'_, crate::DbState>,
    locks: State<'_, LockState>,
    remote_skill_id: i64,
    project_id: i64,
) -> Result<crate::models::SyncResult, String> {
    let db = db.inner().clone();
    let locks = locks.inner().clone();

    task::spawn_blocking(move || sync_remote_skill_to_tools_locked(&db, remote_skill_id, project_id))
        .await
        .map_err(|e| format!("Task join error: {}", e))
}

#[tauri::command]
pub async fn sync_remote_installations(
    db: State<'_, crate::DbState>,
    locks: State<'_, LockState>,
    project_id: Option<i64>,
    market_id: Option<i64>,
) -> Result<crate::models::SyncResult, String> {
    let db = db.inner().clone();
    let locks = locks.inner().clone();

    task::spawn_blocking(move || -> Result<crate::models::SyncResult, String> {
        let installations = db.list_remote_installations(project_id, market_id)?;
        if installations.is_empty() {
            return Ok(crate::models::SyncResult {
                skill_id: 0,
                skill_name: "".to_string(),
                synced_to: 0,
                errors: Vec::new(),
            });
        }
        let mut total_synced = 0usize;
        let mut errors = Vec::new();
        let mut last_name = String::new();
        for inst in installations {
            match sync_remote_skill_to_tools_locked(&db, inst.remote_skill_id, inst.project_id) {
                Ok(result) => {
                    total_synced = total_synced.saturating_add(result.synced_to);
                    errors.extend(result.errors);
                    last_name = result.skill_name;
                }
                Err(err) => errors.push(err),
            }
        }
        Ok(crate::models::SyncResult {
            skill_id: 0,
            skill_name: last_name,
            synced_to: total_synced,
            errors,
        })
    })
    .await
    .map_err(|e| format!("Task join error: {}", e))
}

fn sync_remote_skill_to_tools_locked(
    db: &Database,
    remote_skill_id: i64,
    project_id: i64,
) -> Result<crate::models::SyncResult, String> {
    let remote = db
        .list_remote_skills(Some(remote_skill_id))?
        .into_iter()
        .next()
        .ok_or_else(|| format!("Remote skill not found: {}", remote_skill_id))?;
    let skill_name = remote.skill_name.clone();
    let _lock = locks.acquire_blocking(project_id, &skill_name);

    if !remote.is_installed {
        return Err("Remote skill is not downloaded to remote SSOT".into());
    }
    let ssot = PathBuf::from(&remote.ssot_path);
    if !ssot.exists() || !ssot.join("SKILL.md").exists() {
        return Err(format!("Remote SSOT missing: {}", remote.ssot_path));
    }

    sync::ensure_ssot_dir()?;
    let ssot_target = sync::ssot_path(&skill_name, project_id)?;
    if &ssot_target != &ssot {
        if ssot_target.exists() {
            sync::replace_directory(&ssot, &ssot_target)?;
        } else {
            sync::copy_directory(&ssot, &ssot_target)?;
        }
    }
    sync::create_remote_marker(&ssot_target)?;

    let tool_paths = db.get_tool_paths()?;
    let mut synced_to = 0usize;
    let mut errors = Vec::new();

    for (tool_id, global_path, _project_rel_path) in &tool_paths {
        let expanded = match crate::scanner::expand_path(global_path) {
            Ok(path) => path,
            Err(err) => {
                errors.push(format!("Path expand failed for tool {}: {}", tool_id, err));
                continue;
            }
        };
        let target_dir = expanded.join(&skill_name);
        let result = if target_dir.exists() {
            sync::replace_directory(&ssot_target, &target_dir)
        } else {
            sync::copy_directory(&ssot_target, &target_dir)
        };
        match result {
            Ok(()) => synced_to += 1,
            Err(err) => errors.push(format!("Tool {}: {}", tool_id, err)),
        }
    }

    Ok(crate::models::SyncResult { skill_id: remote.id, skill_name, synced_to, errors })
}

fn remove_remote_skill_tool_copies(
    db: &Database,
    remote: &crate::market::RemoteSkill,
    project_id: i64,
) -> Result<(), String> {
    if !remote.is_installed {
        return Ok(());
    }
    let ssot = PathBuf::from(&remote.ssot_path);
    if !ssot.exists() || !ssot.join("SKILL.md").exists() {
        return Ok(());
    }

    let tool_paths = db.get_tool_paths()?;
    for (_tool_id, global_path, _project_rel_path) in &tool_paths {
        let expanded = match crate::scanner::expand_path(global_path) {
            Ok(path) => path,
            Err(_) => continue,
        };
        let target_dir = expanded.join(&remote.skill_name);
        if target_dir.exists() {
            let _ = sync::remove_installed_skill(&target_dir);
        }
    }
    Ok(())
}
''')
])
