use crate::market::{Market, MarketSyncResult, RemoteSkill, RemoteSkillUpdate, MarketTemplate};
use crate::models::SyncResult;
use crate::{hash, sync, DbState, LockState};
use std::path::PathBuf;
use tauri::State;
use tokio::task;

#[tauri::command]
pub fn list_markets(db: State<DbState>) -> Result<Vec<Market>, String> {
    db.list_markets()
}

#[tauri::command]
pub fn add_market(
    db: State<DbState>,
    provider: String,
    owner: String,
    name: String,
    branch: String,
) -> Result<Market, String> {
    let id = crate::hash::compute_id_hash(&format!("{}/{}/{}", provider, owner, name));
    let now = now_str();
    let market = crate::market::Market {
        id,
        provider,
        owner,
        name,
        branch,
        enabled: true,
        last_indexed_at: None,
        last_checked_at: None,
        created_at: now.clone(),
        updated_at: now,
    };
    db.add_market(&market)
}

#[tauri::command]
pub fn update_market(
    db: State<DbState>,
    id: i64,
    provider: String,
    owner: String,
    name: String,
    branch: String,
    enabled: bool,
) -> Result<Market, String> {
    let now = now_str();
    let market = crate::market::Market {
        id,
        provider,
        owner,
        name,
        branch,
        enabled,
        last_indexed_at: None,
        last_checked_at: None,
        created_at: String::new(),
        updated_at: now,
    };
    db.update_market(&market)
}

#[tauri::command]
pub fn delete_market(db: State<DbState>, id: i64) -> Result<(), String> {
    db.delete_market(id)
}

#[tauri::command]
pub fn list_market_templates() -> Result<Vec<MarketTemplate>, String> {
    Ok(crate::market::get_all_market_templates())
}

#[tauri::command]
pub async fn sync_market_index(
    db: State<'_, DbState>,
    locks: State<'_, LockState>,
    market_id: i64,
) -> Result<MarketSyncResult, String> {
    let db = db.inner().clone();
    let locks = locks.inner().clone();

    task::spawn_blocking(move || sync_market_index_inner(&db, &locks, market_id))
        .await
        .map_err(|e| format!("Task join error: {}", e))?
}

#[tauri::command]
pub async fn sync_all_market_indices(
    db: State<'_, DbState>,
    locks: State<'_, LockState>,
) -> Result<Vec<MarketSyncResult>, String> {
    let db = db.inner().clone();
    let locks = locks.inner().clone();

    task::spawn_blocking(move || -> Result<Vec<MarketSyncResult>, String> {
        let markets = db.list_markets()?.into_iter().filter(|m| m.enabled).collect::<Vec<_>>();
        if markets.is_empty() {
            return Ok(Vec::new());
        }
        let mut results = Vec::with_capacity(markets.len());
        for market in markets {
            results.push(sync_market_index_inner(&db, &locks, market.id)?);
        }
        Ok(results)
    })
    .await
    .map_err(|e| format!("Task join error: {}", e))?
}

#[tauri::command]
pub fn list_remote_skills(
    db: State<DbState>,
    market_id: Option<i64>,
) -> Result<Vec<RemoteSkill>, String> {
    db.list_remote_skills(market_id)
}

#[tauri::command]
pub async fn download_remote_skill(
    db: State<'_, DbState>,
    locks: State<'_, LockState>,
    remote_skill_id: i64,
) -> Result<SyncResult, String> {
    let db = db.inner().clone();
    let locks = locks.inner().clone();

    task::spawn_blocking(move || -> Result<SyncResult, String> {
        let remote = db
            .list_remote_skills(Some(remote_skill_id))?
            .into_iter()
            .next()
            .ok_or_else(|| format!("Remote skill not found: {}", remote_skill_id))?;
        let skill_name = remote.skill_name.clone();
        let _lock = locks.acquire_blocking(remote.market_id, &skill_name);
        let market = db
            .list_markets()?
            .into_iter()
            .find(|m| m.id == remote.market_id)
            .ok_or_else(|| format!("Market not found: {}", remote.market_id))?;

        let dest = sync::remote_ssot_path(remote.market_id, &skill_name)?;
        if dest.exists() {
            std::fs::remove_dir_all(&dest).map_err(|e| format!("Failed to clear remote SSOT: {}", e))?;
        }
        std::fs::create_dir_all(&dest).map_err(|e| format!("Failed to create remote SSOT dir: {}", e))?;
        let parsed = crate::providers::github::GitHubProvider::download_skill_to_temp(
            &market,
            &crate::market::RemoteSkillMeta {
                skill_name: remote.skill_name.clone(),
                description: remote.description.clone(),
                remote_url: remote.remote_url.clone(),
            },
        )?;
        sync::replace_directory(&parsed.directory, &dest)?;
        sync::create_remote_marker(&dest)?;

        let remote_content_hash = hash::compute_content_hash(&dest).unwrap_or_default();
        let remote_core_hash = hash::compute_core_hash(&dest.join("SKILL.md")).unwrap_or_default();

        db.upsert_remote_skill(&crate::market::RemoteSkill {
            id: remote.id,
            market_id: remote.market_id,
            skill_name: remote.skill_name,
            description: remote.description,
            remote_url: remote.remote_url,
            ssot_path: dest.to_string_lossy().to_string(),
            remote_content_hash,
            remote_core_hash,
            is_installed: true,
            installed_at: Some(now_str()),
            created_at: remote.created_at,
            updated_at: now_str(),
        })?;

        Ok(SyncResult { skill_id: remote.id, skill_name, synced_to: 1, errors: Vec::new() })
    })
    .await
    .map_err(|e| format!("Task join error: {}", e))?
}

#[tauri::command]
pub async fn sync_remote_skill_to_tools(
    db: State<'_, DbState>,
    locks: State<'_, LockState>,
    remote_skill_id: i64,
) -> Result<SyncResult, String> {
    let db = db.inner().clone();
    let locks = locks.inner().clone();

    task::spawn_blocking(move || -> Result<SyncResult, String> {
        let remote = db
            .list_remote_skills(Some(remote_skill_id))?
            .into_iter()
            .next()
            .ok_or_else(|| format!("Remote skill not found: {}", remote_skill_id))?;
        let skill_name = remote.skill_name.clone();
        let _lock = locks.acquire_blocking(remote.market_id, &skill_name);

        if !remote.is_installed {
            return Err("Remote skill is not downloaded to remote SSOT".into());
        }
        let ssot = PathBuf::from(&remote.ssot_path);
        if !ssot.exists() || !ssot.join("SKILL.md").exists() {
            return Err(format!("Remote SSOT missing: {}", remote.ssot_path));
        }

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
                sync::replace_directory(&ssot, &target_dir)
            } else {
                sync::copy_directory(&ssot, &target_dir)
            };

            match result {
                Ok(()) => synced_to += 1,
                Err(err) => errors.push(format!("Tool {}: {}", tool_id, err)),
            }
        }

        Ok(SyncResult { skill_id: remote.id, skill_name, synced_to, errors })
    })
    .await
    .map_err(|e| format!("Task join error: {}", e))?
}

#[tauri::command]
pub async fn check_remote_updates(
    db: State<'_, DbState>,
    _locks: State<'_, LockState>,
    market_id: Option<i64>,
) -> Result<Vec<RemoteSkillUpdate>, String> {
    let db = db.inner().clone();

    task::spawn_blocking(move || -> Result<Vec<RemoteSkillUpdate>, String> {
        let mut updates = Vec::new();
        let skills = if let Some(mid) = market_id {
            db.list_remote_skills(Some(mid))?
        } else {
            db.list_remote_skills(None)?
        };

        for remote in skills {
            if !remote.is_installed {
                continue;
            }

            let ssot = PathBuf::from(&remote.ssot_path);
            let current_hash = if ssot.exists() && ssot.join("SKILL.md").exists() {
                hash::compute_content_hash(&ssot).ok()
            } else {
                None
            };

            let market = db
                .list_markets()
                .ok()
                .into_iter()
                .flatten()
                .find(|market| market.id == remote.market_id);

            let remote_head_hash = market
                .and_then(|market| {
                    crate::providers::github::GitHubProvider::download_skill_to_temp(
                        &market,
                        &crate::market::RemoteSkillMeta {
                            skill_name: remote.skill_name.clone(),
                            description: remote.description.clone(),
                            remote_url: remote.remote_url.clone(),
                        },
                    )
                    .ok()
                })
                .and_then(|parsed| hash::compute_content_hash(&parsed.directory).ok());

            if remote_head_hash.as_deref() != Some(remote.remote_content_hash.as_str()) {
                updates.push(crate::market::RemoteSkillUpdate {
                    id: remote.id,
                    market_id: remote.market_id,
                    skill_name: remote.skill_name.clone(),
                    remote_url: remote.remote_url,
                    ssot_path: remote.ssot_path.clone(),
                    old_hash: remote.remote_content_hash.clone(),
                    new_hash: current_hash.unwrap_or_default(),
                    has_changes: true,
                });
            }
        }

        Ok(updates)
    })
    .await
    .map_err(|e| format!("Task join error: {}", e))?
}

#[tauri::command]
pub async fn get_remote_skill_diff(
    db: State<'_, DbState>,
    remote_skill_id: i64,
) -> Result<crate::diff::SkillDiff, String> {
    let db = db.inner().clone();

    task::spawn_blocking(move || -> Result<crate::diff::SkillDiff, String> {
        let remote = db
            .list_remote_skills(Some(remote_skill_id))?
            .into_iter()
            .next()
            .ok_or_else(|| format!("Remote skill not found: {}", remote_skill_id))?;

        if !remote.is_installed {
            return Err("Remote skill is not downloaded to remote SSOT".into());
        }

        let source = PathBuf::from(&remote.ssot_path);
        let tool = remote_ssot_tool_snapshot(remote.market_id, &remote.skill_name)?;
        crate::diff::compute_skill_diff(&source, &tool, &remote.skill_name)
    })
    .await
    .map_err(|e| format!("Task join error: {}", e))?
}

#[allow(dead_code)]
fn sync_market_index_blocking(
    db: &crate::db::Database,
    locks: &crate::lock::LockManager,
    market_id: i64,
) -> Result<crate::market::MarketSyncResult, String> {
    sync_market_index_inner(db, locks, market_id)
}

fn remote_ssot_tool_snapshot(market_id: i64, skill_name: &str) -> Result<PathBuf, String> {
    let tmp = std::env::temp_dir().join(format!("skill-market-diff-{}-{}", market_id, skill_name));
    std::fs::create_dir_all(&tmp).map_err(|e| format!("Failed to create diff temp dir: {}", e))?;
    let src = sync::remote_ssot_path(market_id, skill_name)?;
    if !src.exists() {
        return Err(format!("Remote SSOT not found: {}", src.display()));
    }
    let dest = tmp.join(skill_name);
    sync::copy_directory(&src, &dest)?;
    Ok(dest)
}

fn now_str() -> String {
    chrono::Utc::now().to_rfc3339()
}


fn sync_market_index_inner(
    db: &crate::db::Database,
    _locks: &crate::lock::LockManager,
    market_id: i64,
) -> Result<MarketSyncResult, String> {
    let market = db
        .list_markets()?
        .into_iter()
        .find(|m| m.id == market_id)
        .ok_or_else(|| format!("Market not found: {}", market_id))?;
    if !market.enabled {
        return Err("Market is disabled".into());
    }

    let provider = crate::providers::github::GitHubProvider;
    let metas = provider.fetch_index(&market).map_err(|e| e.to_string())?;
    let mut result = MarketSyncResult {
        market_id,
        skills_found: metas.len(),
        skills_new: 0,
        skills_updated: 0,
        errors: Vec::new(),
    };

    let mut scanned = 0usize;
    for meta in metas {
        let skill_name = meta.skill_name.clone();
        let dest = sync::remote_ssot_path(market_id, &skill_name)?;
        let installed = dest.join("SKILL.md").exists();

        let content_hash = if installed {
            hash::compute_content_hash(&dest).ok()
        } else if let Ok(parsed) = crate::providers::github::GitHubProvider::download_skill_to_temp(&market, &meta) {
            hash::compute_content_hash(&parsed.directory).ok()
        } else {
            None
        };
        let core_hash = if installed {
            hash::compute_core_hash(&dest.join("SKILL.md")).ok()
        } else if let Ok(parsed) = crate::providers::github::GitHubProvider::download_skill_to_temp(&market, &meta) {
            hash::compute_core_hash(&parsed.directory.join("SKILL.md")).ok()
        } else {
            None
        };

        let skill = crate::market::RemoteSkill {
            id: crate::hash::compute_id_hash(&format!("{}:{}", market_id, skill_name)),
            market_id,
            skill_name: skill_name.clone(),
            description: meta.description,
            remote_url: meta.remote_url,
            ssot_path: dest.to_string_lossy().to_string(),
            remote_content_hash: content_hash.unwrap_or_default(),
            remote_core_hash: core_hash.unwrap_or_default(),
            is_installed: installed,
            installed_at: if installed { Some(now_str()) } else { None },
            created_at: now_str(),
            updated_at: now_str(),
        };

        if installed {
            result.skills_updated = result.skills_updated.saturating_add(1);
        } else {
            result.skills_new = result.skills_new.saturating_add(1);
        }

        if let Err(err) = db.upsert_remote_skill(&skill) {
            result.errors.push(format!("Failed to upsert {}: {}", skill_name, err));
        }

        scanned += 1;
    }

    if let Err(err) = db.update_market(&crate::market::Market {
        id: market.id,
        provider: market.provider,
        owner: market.owner,
        name: market.name,
        branch: market.branch,
        enabled: market.enabled,
        last_indexed_at: Some(now_str()),
        last_checked_at: market.last_checked_at,
        created_at: market.created_at,
        updated_at: now_str(),
    }) {
        result.errors.push(format!("Failed to update market timestamp: {}", err));
    }

    log::info!(
        "Synced market {} with {} scanned skills ({} new, {} updated)",
        market_id,
        scanned,
        result.skills_new,
        result.skills_updated,
    );
    Ok(result)
}
