use crate::market::{Market, RemoteSkillMeta};
use std::path::PathBuf;

pub struct ParsedSkill {
    pub directory: PathBuf,
    temp_root: PathBuf,
}

impl Drop for ParsedSkill {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.temp_root);
    }
}

pub struct GitHubProvider;

impl GitHubProvider {
    #[allow(dead_code)]
    pub fn name(&self) -> &str {
        "github"
    }

    pub fn archive_url(&self, market: &Market) -> String {
        let primary = format!(
            "https://codeload.github.com/{}/{}/zip/refs/heads/{}",
            market.owner, market.name, market.branch
        );
        if market.branch == "main" {
            return primary;
        }
        let candidates = [
            format!(
                "https://codeload.github.com/{}/{}/zip/refs/heads/main",
                market.owner, market.name
            ),
            format!(
                "https://codeload.github.com/{}/{}/zip/refs/heads/master",
                market.owner, market.name
            ),
        ];
        for candidate in candidates.iter() {
            if candidate == &primary {
                continue;
            }
            if remote_exists(candidate) {
                return candidate.clone();
            }
        }
        primary
    }

    pub fn fetch_index(&self, market: &Market) -> Result<Vec<RemoteSkillMeta>, String> {
        let archive_url = self.archive_url(market);
        let temp_root = std::env::temp_dir().join(format!(
            "skill-market-index-{}-{}-{}",
            sanitize(&market.owner),
            sanitize(&market.name),
            sanitize(&market.branch)
        ));
        let _ = std::fs::remove_dir_all(&temp_root);
        std::fs::create_dir_all(&temp_root).map_err(|e| format!("Failed to create temp dir: {}", e))?;

        let zip_path = temp_root.join("repo.zip");
        let unzip_dir = temp_root.join("repo");
        download_bytes(&archive_url, &zip_path).map_err(|e| format!("Failed to download GitHub repo zip from {}: {}", archive_url, e))?;
        extract_zip(&zip_path, &unzip_dir).map_err(|e| format!("Failed to unzip repo: {}", e))?;

        let mut skills = Vec::new();
        let mut scanned = 0u32;
        scan_dir(&unzip_dir, &mut skills, &mut scanned, market)?;
        Ok(skills)
    }

    #[allow(dead_code)]
    pub fn download_skill(&self, market: &Market, skill: &RemoteSkillMeta) -> Result<PathBuf, String> {
        let temp_root = std::env::temp_dir().join(format!(
            "skill-market-download-{}-{}-{}",
            sanitize(&market.owner),
            sanitize(&market.name),
            sanitize(&market.branch)
        ));
        let _ = std::fs::remove_dir_all(&temp_root);
        std::fs::create_dir_all(&temp_root).map_err(|e| format!("Failed to create temp download dir: {}", e))?;

        let zip_path = temp_root.join("repo.zip");
        let unzip_dir = temp_root.join("repo");
        let archive_url = self.archive_url(market);

        download_bytes(&archive_url, &zip_path).map_err(|e| format!("Failed to download {}: {}", archive_url, e))?;
        extract_zip(&zip_path, &unzip_dir).map_err(|e| format!("Failed to extract {}: {}", archive_url, e))?;

        let skill_dir = find_skill_dir(&unzip_dir, &skill.skill_name)?;
        Ok(skill_dir)
    }

    pub fn download_skill_to_temp(
        market: &Market,
        meta: &RemoteSkillMeta,
    ) -> Result<ParsedSkill, String> {
        let temp_root = std::env::temp_dir().join(format!(
            "skill-market-download-{}-{}-{}",
            sanitize(&market.owner),
            sanitize(&market.name),
            sanitize(&market.branch)
        ));
        let _ = std::fs::remove_dir_all(&temp_root);
        std::fs::create_dir_all(&temp_root).map_err(|e| format!("Failed to create temp download dir: {}", e))?;

        let zip_path = temp_root.join("repo.zip");
        let unzip_dir = temp_root.join("repo");
        let archive_url = GitHubProvider.archive_url(market);

        download_bytes(&archive_url, &zip_path).map_err(|e| format!("Failed to download {}: {}", archive_url, e))?;
        extract_zip(&zip_path, &unzip_dir).map_err(|e| format!("Failed to extract {}: {}", archive_url, e))?;

        let skill_dir = find_skill_dir(&unzip_dir, &meta.skill_name)?;
        Ok(ParsedSkill { directory: skill_dir, temp_root })
    }
}

fn download_bytes(url: &str, dest: &PathBuf) -> Result<(), String> {
    let response = reqwest::blocking::get(url)
        .map_err(|e| format!("Request failed: {}", e))?
        .error_for_status()
        .map_err(|e| format!("Remote archive error: {}", e))?;
    std::fs::write(dest, response.bytes().map_err(|e| e.to_string())?)
        .map_err(|e| format!("Failed to write zip: {}", e))?;
    Ok(())
}

fn extract_zip(zip_path: &PathBuf, dest: &PathBuf) -> Result<(), String> {
    std::fs::create_dir_all(dest).map_err(|e| format!("Failed to create unzip dir: {}", e))?;
    let file = std::fs::File::open(zip_path).map_err(|e| format!("Failed to open zip: {}", e))?;
    let mut archive = zip::ZipArchive::new(file).map_err(|e| format!("Failed to read zip: {}", e))?;
    archive.extract(dest).map_err(|e| format!("Failed to extract zip: {}", e))?;
    Ok(())
}

fn find_skill_dir(root: &PathBuf, skill_name: &str) -> Result<PathBuf, String> {
    let mut found = Vec::new();
    collect_skill_dirs(root, &mut found)?;

    let exact = found.into_iter().find(|path| {
        path.file_name().and_then(|name| name.to_str()) == Some(skill_name)
    });

    exact.ok_or_else(|| format!("Skill directory not found: {}", skill_name))
}

fn collect_skill_dirs(dir: &PathBuf, out: &mut Vec<PathBuf>) -> Result<(), String> {
    for entry in std::fs::read_dir(dir).map_err(|e| format!("Failed to read dir: {}", e))? {
        let entry = entry.map_err(|e| format!("Failed to read entry: {}", e))?;
        let path = entry.path();
        if path.is_dir() {
            if path.join("SKILL.md").exists() {
                out.push(path);
            } else {
                collect_skill_dirs(&path, out)?;
            }
        }
    }
    Ok(())
}

fn scan_dir(dir: &PathBuf, skills: &mut Vec<RemoteSkillMeta>, _scanned: &mut u32, market: &Market) -> Result<(), String> {
    let repo_prefix = format!("{}-{}/", sanitize(&market.owner), sanitize(&market.name));
    let entries = std::fs::read_dir(dir).map_err(|e| format!("Failed to read dir: {}", e))?;
    for entry in entries {
        let entry = entry.map_err(|e| format!("Failed to read entry: {}", e))?;
        let path = entry.path();
        if path.is_dir() {
            scan_dir(&path, skills, _scanned, market)?;
        } else if path.file_name().map(|n| n == "SKILL.md").unwrap_or(false) {
            let skill_dir = path.parent().map(|p| p.to_path_buf()).unwrap_or_default();
            let name = skill_dir.file_name().map(|n| n.to_string_lossy().to_string()).unwrap_or_default();
            let description = extract_frontmatter_description(&skill_dir.join("SKILL.md"));
            let relative = skill_dir.display().to_string();
            let remote_url = if let Some(rel) = relative.strip_prefix(&repo_prefix) {
                format!("https://github.com/{}/{}/blob/{}/{}", market.owner, market.name, market.branch, rel)
            } else {
                format!("https://github.com/{}/{}/tree/{}/{}", market.owner, market.name, market.branch, relative)
            };
            skills.push(RemoteSkillMeta { skill_name: name, description, remote_url });
        }
    }
    Ok(())
}

fn extract_frontmatter_description(skill_md: &PathBuf) -> Option<String> {
    let content = std::fs::read_to_string(skill_md).ok()?;
    let mut lines = content.lines();
    let first = lines.next()?.trim();
    if first != "---" {
        return None;
    }
    for line in lines {
        let trimmed = line.trim();
        if trimmed == "---" {
            return None;
        }
        if let Some(rest) = trimmed.strip_prefix("description:") {
            let value = rest.trim().trim_start_matches('"').trim_end_matches('"').trim();
            if !value.is_empty() {
                return Some(value.to_string());
            }
            return None;
        }
    }
    None
}

fn remote_exists(url: &str) -> bool {
    reqwest::blocking::Client::builder()
        .build()
        .ok()
        .and_then(|client| client.head(url).send().ok())
        .map(|response| response.status().is_success())
        .unwrap_or(false)
}

fn sanitize(value: &str) -> String {
    value.chars().fold(String::new(), |mut acc, ch| {
        if ch.is_ascii_alphanumeric() || matches!(ch, '-' | '_' | '.') {
            acc.push(ch);
        } else {
            acc.push('_');
        }
        acc
    })
}
