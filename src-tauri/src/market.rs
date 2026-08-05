// Copyright (c) 2026 Skill Manager Contributors
// SPDX-License-Identifier: AGPL-3.0-only

use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Market {
    pub id: i64,
    pub provider: String,
    pub owner: String,
    pub name: String,
    pub branch: String,
    pub enabled: bool,
    pub last_indexed_at: Option<String>,
    pub last_checked_at: Option<String>,
    pub created_at: String,
    pub updated_at: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct RemoteSkill {
    pub id: i64,
    pub market_id: i64,
    pub skill_name: String,
    pub description: Option<String>,
    pub remote_url: String,
    pub ssot_path: String,
    pub remote_content_hash: String,
    pub remote_core_hash: String,
    pub is_installed: bool,
    pub installed_at: Option<String>,
    pub created_at: String,
    pub updated_at: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct RemoteSkillMeta {
    pub skill_name: String,
    pub description: Option<String>,
    pub remote_url: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct RemoteSkillUpdate {
    pub id: i64,
    pub market_id: i64,
    pub skill_name: String,
    pub remote_url: String,
    pub ssot_path: String,
    pub old_hash: String,
    pub new_hash: String,
    pub has_changes: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct MarketSyncResult {
    pub market_id: i64,
    pub skills_found: usize,
    pub skills_new: usize,
    pub skills_updated: usize,
    pub errors: Vec<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct MarketTemplate {
    pub id: String,
    pub label: String,
    pub description: String,
    pub provider: String,
    pub owner: String,
    pub name: String,
    pub branch: String,
    pub kind: String,
    pub root_skill: bool,
}

pub fn get_all_market_templates() -> Vec<MarketTemplate> {
    vec![
        MarketTemplate {
            id: "anthropic-skills".into(),
            label: "Anthropic Skills".into(),
            description: "Anthropic 官方示例与参考 Skills 广场。".into(),
            provider: "github".into(),
            owner: "anthropics".into(),
            name: "skills".into(),
            branch: "main".into(),
            kind: "standard".into(),
            root_skill: false,
        },
        MarketTemplate {
            id: "superpowers-skills".into(),
            label: "Superpowers Skills".into(),
            description: "可组合的工程技能集，适合编码代理使用。".into(),
            provider: "github".into(),
            owner: "obra".into(),
            name: "superpowers".into(),
            branch: "main".into(),
            kind: "standard".into(),
            root_skill: false,
        },
        MarketTemplate {
            id: "mattpocock-skills".into(),
            label: "Matt Pocock Skills".into(),
            description: "面向真实工程场景的 Skills 集合，强调可复用与可组合。".into(),
            provider: "github".into(),
            owner: "mattpocock".into(),
            name: "skills".into(),
            branch: "main".into(),
            kind: "standard".into(),
            root_skill: false,
        },
        MarketTemplate {
            id: "andrej-karpathy-skill".into(),
            label: "Karpathy Skill".into(),
            description: "单文件非标准 Skill 示例，用于改善 Claude Code 行为。".into(),
            provider: "github".into(),
            owner: "multica-ai".into(),
            name: "andrej-karpathy-skills".into(),
            branch: "main".into(),
            kind: "nonstandard".into(),
            root_skill: true,
        },
        MarketTemplate {
            id: "khazix-skills".into(),
            label: "Khazix Skills".into(),
            description: "非标准广场示例：仓库下只有一个 Skill，无 JSON 清单。".into(),
            provider: "github".into(),
            owner: "KKKKhazix".into(),
            name: "khazix-skills".into(),
            branch: "main".into(),
            kind: "nonstandard".into(),
            root_skill: true,
        },
    ]
}
