// Copyright (c) 2026 Skill Manager Contributors
// SPDX-License-Identifier: AGPL-3.0-only

//! Recursive `SKILL.md` discovery over a verified repository snapshot (#32).
//!
//! The rule is layout-agnostic, as the market-cache design specifies (§4.2):
//! walk down from the repository root, treat every directory that holds a
//! `SKILL.md` as exactly one skill, stop descending into that directory, skip
//! hidden entries and archive-only metadata, fall back to the directory name
//! when the front matter has no usable `name`, and isolate per-skill failures so
//! one broken `SKILL.md` never hides the other skills of the same repository.
//!
//! Everything here is pure filesystem work over an already extracted snapshot:
//! no network, no database, no app paths. That is what makes it driveable from
//! a `tempfile::TempDir` in tests.

use crate::hash;
use crate::ops::market_snapshot::normalize_repo_path;
use crate::scanner;
use std::collections::HashSet;
use std::fs;
use std::path::{Path, PathBuf};

/// Name of the file that turns a directory into a skill.
pub(crate) const SKILL_FILE: &str = "SKILL.md";

/// One skill found in the repository tree.
#[derive(Debug, Clone)]
pub(crate) struct DiscoveredSkill {
    /// Skill identity: the front-matter `name`, or the directory name when the
    /// front matter has none. Unique inside one repository scan.
    pub(crate) name: String,
    /// Repository-relative directory of the skill, normalized with forward
    /// slashes. Empty when the repository root itself is the skill.
    pub(crate) repo_path: String,
    /// Repository-relative path of the skill's `SKILL.md`, e.g. `/a/b/SKILL.md`.
    pub(crate) skill_md_repo_path: String,
    pub(crate) description: Option<String>,
    /// Content hash over `SKILL.md` alone — exactly what the single-file install
    /// writes into SSOT today, so `check_remote_updates` reports no phantom diff.
    pub(crate) content_hash: String,
    /// Core identity hash over `SKILL.md` — stable across copies.
    pub(crate) core_hash: String,
}

/// Result of scanning one repository tree.
#[derive(Debug, Default)]
pub(crate) struct DiscoveryReport {
    pub(crate) skills: Vec<DiscoveredSkill>,
    /// Per-skill failures. A non-empty list never removes the skills that were
    /// discovered successfully.
    pub(crate) errors: Vec<String>,
}

/// Scan `repo_root` recursively for skills.
///
/// `repository_name` is the display fallback for a repository-root skill: the
/// snapshot root directory is named after the archive wrapper (`repo-<sha>`),
/// not after the repository, so its directory name is meaningless to the user.
pub(crate) fn discover_skills(repo_root: &Path, repository_name: &str) -> DiscoveryReport {
    let mut report = DiscoveryReport::default();
    if !repo_root.is_dir() {
        report.errors.push(format!(
            "repository snapshot is not a directory: {}",
            repo_root.display()
        ));
        return report;
    }
    let mut used_names = HashSet::new();
    walk(repo_root, repo_root, repository_name, &mut used_names, &mut report);
    report
}

/// Depth-first walk. Returns as soon as the current directory is a skill, so a
/// skill's own subdirectories are never indexed a second time.
fn walk(
    repo_root: &Path,
    dir: &Path,
    repository_name: &str,
    used_names: &mut HashSet<String>,
    report: &mut DiscoveryReport,
) {
    if dir.join(SKILL_FILE).is_file() {
        record_skill(repo_root, dir, repository_name, used_names, report);
        return;
    }
    let mut subdirs = match read_subdirs(dir) {
        Ok(dirs) => dirs,
        Err(e) => {
            report.errors.push(e);
            return;
        }
    };
    // Deterministic order: the index and the duplicate-name suffixing must not
    // depend on filesystem iteration order.
    subdirs.sort();
    for subdir in subdirs {
        walk(repo_root, &subdir, repository_name, used_names, report);
    }
}

fn record_skill(
    repo_root: &Path,
    dir: &Path,
    repository_name: &str,
    used_names: &mut HashSet<String>,
    report: &mut DiscoveryReport,
) {
    let relative = dir.strip_prefix(repo_root).unwrap_or_else(|_| Path::new(""));
    let repo_path = match normalize_repo_path(&relative.to_string_lossy()) {
        Ok(path) => path,
        Err(e) => {
            report.errors.push(format!(
                "{}: {e}",
                relative.to_string_lossy().replace('\\', "/")
            ));
            return;
        }
    };

    let directory_name = dir
        .file_name()
        .map(|n| n.to_string_lossy().to_string())
        .unwrap_or_default();
    let fallback_name = if repo_path.is_empty() {
        repository_name.trim().to_string()
    } else {
        directory_name.clone()
    };
    let label = if repo_path.is_empty() {
        "/".to_string()
    } else {
        format!("/{repo_path}")
    };
    let skill_md = dir.join(SKILL_FILE);

    // A broken front matter must not hide the other skills of the repository:
    // record which `repo_path` failed and keep going with the fallback name.
    let (parsed_name, description) = match fs::read_to_string(&skill_md) {
        Ok(content) => match scanner::parse_front_matter(&content, dir) {
            Ok((name, description)) => (name, description),
            Err(e) => {
                report.errors.push(format!("{label}: {e}"));
                (directory_name.clone(), None)
            }
        },
        Err(e) => {
            report.errors.push(format!("{label}: cannot read SKILL.md: {e}"));
            (directory_name.clone(), None)
        }
    };

    // `parse_front_matter` already falls back to the directory name, so an equal
    // value means "no name in the front matter". At the snapshot root that
    // directory is the archive wrapper, hence the repository-name fallback.
    let name = if repo_path.is_empty() && parsed_name.trim() == directory_name {
        fallback_name.clone()
    } else {
        parsed_name
    };
    let name = sanitize_skill_name(&name, &fallback_name);
    let name = unique_skill_name(&name, &repo_path, used_names);

    // The content hash deliberately stays "SKILL.md only".
    // `download_remote_skill_to_ssot` still writes just that one file into SSOT
    // and `check_remote_updates` compares this hash with the on-disk SSOT copy,
    // so hashing the whole skill directory now would flag every skill that ships
    // auxiliary files as permanently out of date. Whole-tree hashing arrives
    // together with the cache-based install that copies those files (#33).
    let content_hash = match skill_md_only_content_hash(&skill_md) {
        Ok(hash_value) => hash_value,
        Err(e) => {
            report.errors.push(format!("{label}: content hash failed: {e}"));
            return;
        }
    };
    let core_hash = match hash::compute_core_hash(&skill_md) {
        Ok(hash_value) => hash_value,
        Err(e) => {
            report.errors.push(format!("{label}: core hash failed: {e}"));
            return;
        }
    };

    report.skills.push(DiscoveredSkill {
        name,
        repo_path: repo_path.clone(),
        skill_md_repo_path: if repo_path.is_empty() {
            format!("/{SKILL_FILE}")
        } else {
            format!("/{repo_path}/{SKILL_FILE}")
        },
        description,
        content_hash,
        core_hash,
    });
}

/// `compute_content_hash` over a directory that holds nothing but `skill_md`,
/// which is the shape of an SSOT copy written by the single-file install.
fn skill_md_only_content_hash(skill_md: &Path) -> Result<String, String> {
    let staging = tempfile::tempdir()
        .map_err(|e| format!("cannot create a hashing scratch dir: {e}"))?;
    fs::copy(skill_md, staging.path().join(SKILL_FILE))
        .map_err(|e| format!("cannot stage SKILL.md for hashing: {e}"))?;
    hash::compute_content_hash(staging.path())
}

/// Subdirectories of `dir`, minus hidden entries and archive metadata.
///
/// Symlinks are skipped instead of followed: a repository can contain a link
/// loop, and the snapshot already holds the real directory when it exists.
fn read_subdirs(dir: &Path) -> Result<Vec<PathBuf>, String> {
    let entries = fs::read_dir(dir)
        .map_err(|e| format!("cannot read snapshot directory {}: {e}", dir.display()))?;
    let mut subdirs = Vec::new();
    for entry in entries {
        let entry = entry.map_err(|e| format!("snapshot entry error in {}: {e}", dir.display()))?;
        let name = entry.file_name().to_string_lossy().to_string();
        if is_ignored_entry_name(&name) {
            continue;
        }
        let file_type = entry
            .file_type()
            .map_err(|e| format!("cannot stat {}: {e}", entry.path().display()))?;
        if file_type.is_dir() {
            subdirs.push(entry.path());
        }
    }
    Ok(subdirs)
}

/// Entries that never belong to a skill tree: hidden files and directories
/// (`.git`, `.DS_Store`, `._*` resource forks) and the metadata macOS/Windows
/// add when a ZIP is extracted (`__MACOSX/`, `Thumbs.db`, `desktop.ini`).
fn is_ignored_entry_name(name: &str) -> bool {
    if name.trim().is_empty() || name.starts_with('.') {
        return true;
    }
    matches!(
        name.to_ascii_lowercase().as_str(),
        "__macosx" | "thumbs.db" | "desktop.ini"
    )
}

/// Keep a front-matter `name` usable as a single SSOT directory component.
/// Anything that could escape the SSOT root falls back to the directory name.
fn sanitize_skill_name(candidate: &str, fallback: &str) -> String {
    let usable = |value: &str| {
        let trimmed = value.trim();
        !trimmed.is_empty()
            && trimmed != "."
            && trimmed != ".."
            && !trimmed.contains('/')
            && !trimmed.contains('\\')
            && !trimmed.contains('\0')
    };
    if usable(candidate) {
        return candidate.trim().to_string();
    }
    if usable(fallback) {
        return fallback.trim().to_string();
    }
    "skill".to_string()
}

/// Two directories may legitimately carry the same name at different depths
/// (`skills/eng/code-review` and `skills/ops/code-review`). `remote_skills` is
/// unique on `(market_id, skill_name)`, so a collision is resolved by
/// qualifying with the repository path and finally by a numeric suffix — every
/// skill keeps its own row, `repo_path` and display URL.
fn unique_skill_name(base: &str, repo_path: &str, used_names: &mut HashSet<String>) -> String {
    if used_names.insert(base.to_string()) {
        return base.to_string();
    }
    if !repo_path.is_empty() {
        let qualified = repo_path.replace('/', "-");
        if used_names.insert(qualified.clone()) {
            return qualified;
        }
    }
    let mut counter = 2usize;
    loop {
        let candidate = format!("{base}-{counter}");
        if used_names.insert(candidate.clone()) {
            return candidate;
        }
        counter += 1;
    }
}

/// Human-facing web URL for a skill at `repo_path`.
///
/// Display only: installation and updates resolve `repo_path` against a cached
/// snapshot and must never parse this URL back into a path.
pub(crate) fn remote_url_for(owner: &str, repo: &str, branch: &str, repo_path: &str) -> String {
    let base = format!(
        "https://github.com/{}/{}/tree/{}",
        owner,
        repo,
        branch.trim_matches('/')
    );
    if repo_path.is_empty() {
        base
    } else {
        format!("{}/{}", base, repo_path)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::path::PathBuf;
    use tempfile::tempdir;

    fn write(dir: &Path, relative: &str, content: &str) {
        let path = dir.join(relative);
        if let Some(parent) = path.parent() {
            fs::create_dir_all(parent).unwrap();
        }
        fs::write(path, content).unwrap();
    }

    fn repo(entries: &[(&str, &str)]) -> tempfile::TempDir {
        let dir = tempdir().unwrap();
        for (relative, content) in entries {
            write(dir.path(), relative, content);
        }
        dir
    }

    fn paths(report: &DiscoveryReport) -> Vec<String> {
        let mut paths: Vec<String> = report
            .skills
            .iter()
            .map(|skill| skill.repo_path.clone())
            .collect();
        paths.sort();
        paths
    }

    fn names(report: &DiscoveryReport) -> Vec<String> {
        let mut names: Vec<String> = report.skills.iter().map(|s| s.name.clone()).collect();
        names.sort();
        names
    }

    // ---------- AC1: one level and arbitrarily deep ----------

    #[test]
    fn discovers_one_level_and_deeply_nested_skills() {
        let dir = repo(&[
            ("alpha/SKILL.md", "---\nname: alpha\n---\nbody"),
            ("beta/SKILL.md", "---\nname: beta\n---\nbody"),
            ("docs/guides/deep/SKILL.md", "---\nname: deep\n---\nbody"),
            ("README.md", "# repo"),
        ]);

        let report = discover_skills(dir.path(), "demo-repo");

        assert!(report.errors.is_empty(), "unexpected errors: {:?}", report.errors);
        assert_eq!(paths(&report), vec!["alpha", "beta", "docs/guides/deep"]);
        assert_eq!(names(&report), vec!["alpha", "beta", "deep"]);
    }

    #[test]
    fn discovers_root_skill_as_a_single_empty_repo_path() {
        let dir = repo(&[
            ("SKILL.md", "---\nname: root-skill\n---\nbody"),
            ("references/notes.md", "aux"),
        ]);

        let report = discover_skills(dir.path(), "demo-repo");

        assert_eq!(report.skills.len(), 1);
        assert_eq!(report.skills[0].repo_path, "");
        assert_eq!(report.skills[0].skill_md_repo_path, "/SKILL.md");
        assert_eq!(report.skills[0].name, "root-skill");
        assert!(!report.skills[0].content_hash.is_empty());
    }

    // ---------- AC2: stop at the first SKILL.md ----------

    // ---------- content hash: SKILL.md only (see #33) ----------

    #[test]
    fn content_hash_covers_skill_md_only_like_the_single_file_install() {
        let dir = repo(&[
            ("nested/skill/SKILL.md", "---\nname: nested\n---\nbody"),
            ("nested/skill/references/checklist.md", "aux"),
            ("nested/skill/scripts/run.sh", "echo hi"),
        ]);

        let report = discover_skills(dir.path(), "demo-repo");
        assert_eq!(report.skills.len(), 1);

        // What `download_remote_skill_to_ssot` leaves in SSOT: SKILL.md alone.
        let installed_shape = tempdir().unwrap();
        fs::copy(
            dir.path().join("nested").join("skill").join(SKILL_FILE),
            installed_shape.path().join(SKILL_FILE),
        )
        .unwrap();

        assert_eq!(
            report.skills[0].content_hash,
            hash::compute_content_hash(installed_shape.path()).unwrap(),
            "the remote content hash must equal the hash of an SSOT copy holding only SKILL.md"
        );
    }



    #[test]
    fn stops_descending_once_a_directory_holds_skill_md() {
        let dir = repo(&[
            ("parent/SKILL.md", "---\nname: parent\n---\nbody"),
            ("parent/child/SKILL.md", "---\nname: child\n---\nbody"),
            ("parent/child/grandchild/SKILL.md", "---\nname: grandchild\n---\nbody"),
            ("sibling/SKILL.md", "---\nname: sibling\n---\nbody"),
        ]);

        let report = discover_skills(dir.path(), "demo-repo");

        assert_eq!(
            paths(&report),
            vec!["parent", "sibling"],
            "a skill directory must not contribute nested duplicates"
        );
        assert_eq!(names(&report), vec!["parent", "sibling"]);
    }

    #[test]
    fn root_skill_stops_the_whole_tree() {
        let dir = repo(&[
            ("SKILL.md", "---\nname: root\n---\nbody"),
            ("nested/SKILL.md", "---\nname: nested\n---\nbody"),
        ]);

        let report = discover_skills(dir.path(), "demo-repo");

        assert_eq!(report.skills.len(), 1, "the root skill owns the repository");
        assert_eq!(report.skills[0].name, "root");
    }

    // ---------- AC3: hidden directories and archive metadata ----------

    #[test]
    fn skips_hidden_directories_and_archive_metadata() {
        let dir = repo(&[
            ("real/SKILL.md", "---\nname: real\n---\nbody"),
            (".hidden/SKILL.md", "---\nname: hidden\n---\nbody"),
            (".git/SKILL.md", "---\nname: git\n---\nbody"),
            ("__MACOSX/._real/SKILL.md", "---\nname: macosx\n---\nbody"),
            ("Thumbs.db", "not a skill"),
            ("desktop.ini", "not a skill"),
            (".DS_Store", "not a skill"),
            ("real/._SKILL.md", "resource fork"),
        ]);

        let report = discover_skills(dir.path(), "demo-repo");

        assert!(report.errors.is_empty(), "unexpected errors: {:?}", report.errors);
        assert_eq!(paths(&report), vec!["real"]);
        assert_eq!(names(&report), vec!["real"]);
    }

    // ---------- AC4: name fallback and per-skill isolation ----------

    #[test]
    fn falls_back_to_the_directory_name_when_the_name_is_missing() {
        let dir = repo(&[
            ("no-name/SKILL.md", "# a skill without front matter\n"),
            ("only-description/SKILL.md", "---\ndescription: just a description\n---\nbody"),
            (
                "named/SKILL.md",
                "---\nname: proper-name\ndescription: ok\n---\nbody",
            ),
        ]);

        let report = discover_skills(dir.path(), "demo-repo");

        assert!(report.errors.is_empty(), "unexpected errors: {:?}", report.errors);
        assert_eq!(
            names(&report),
            vec!["no-name", "only-description", "proper-name"],
            "a missing front-matter name must fall back to the directory name"
        );
    }

    #[test]
    fn root_skill_without_front_matter_falls_back_to_the_repository_name() {
        let dir = repo(&[("SKILL.md", "# no front matter here\n")]);

        let report = discover_skills(dir.path(), "demo-repo");

        assert_eq!(report.skills.len(), 1);
        assert_eq!(
            report.skills[0].name, "demo-repo",
            "the snapshot root is named after the archive wrapper, not the repository"
        );
    }

    #[test]
    fn one_broken_front_matter_does_not_block_the_other_skills() {
        let dir = repo(&[
            ("broken/SKILL.md", "---\nname: [unclosed\n---\nbody"),
            ("healthy/SKILL.md", "---\nname: healthy\n---\nbody"),
            ("deep/healthy-too/SKILL.md", "---\nname: healthy-too\n---\nbody"),
        ]);

        let report = discover_skills(dir.path(), "demo-repo");

        assert_eq!(
            names(&report),
            vec!["broken", "healthy", "healthy-too"],
            "a parse failure keeps the skill with its directory name and never hides siblings"
        );
        assert_eq!(report.errors.len(), 1, "errors: {:?}", report.errors);
        assert!(
            report.errors[0].contains("/broken"),
            "the error must name the failing repo_path: {:?}",
            report.errors
        );
    }

    // ---------- AC5: repo_path and display URL ----------

    #[test]
    fn every_skill_reports_its_repo_path_and_display_url() {
        let dir = repo(&[
            ("SKILL.md", "---\nname: root-skill\n---\nbody"),
            ("flat/SKILL.md", "---\nname: flat\n---\nbody"),
            ("skills/engineering/code-review/SKILL.md", "---\nname: code-review\n---\nbody"),
        ]);

        // Root skill present: the whole tree is one skill.
        let root_only = discover_skills(dir.path(), "demo-repo");
        assert_eq!(root_only.skills.len(), 1);
        assert_eq!(
            remote_url_for("owner", "repo", "main", &root_only.skills[0].repo_path),
            "https://github.com/owner/repo/tree/main"
        );

        // Without the root skill the nested set is indexed with full paths.
        fs::remove_file(dir.path().join("SKILL.md")).unwrap();
        let report = discover_skills(dir.path(), "demo-repo");
        let by_name: std::collections::HashMap<&str, &DiscoveredSkill> = report
            .skills
            .iter()
            .map(|skill| (skill.name.as_str(), skill))
            .collect();

        assert_eq!(by_name["flat"].repo_path, "flat");
        assert_eq!(by_name["flat"].skill_md_repo_path, "/flat/SKILL.md");
        assert_eq!(
            remote_url_for("owner", "repo", "main", &by_name["flat"].repo_path),
            "https://github.com/owner/repo/tree/main/flat"
        );

        assert_eq!(
            by_name["code-review"].repo_path,
            "skills/engineering/code-review"
        );
        assert_eq!(
            by_name["code-review"].skill_md_repo_path,
            "/skills/engineering/code-review/SKILL.md"
        );
        assert_eq!(
            remote_url_for("owner", "repo", "main", &by_name["code-review"].repo_path),
            "https://github.com/owner/repo/tree/main/skills/engineering/code-review"
        );
    }

    #[test]
    fn duplicate_directory_names_keep_distinct_rows() {
        let dir = repo(&[
            ("engineer/code-review/SKILL.md", "---\nname: code-review\n---\nbody"),
            ("ops/code-review/SKILL.md", "---\nname: code-review\n---\nbody"),
        ]);

        let report = discover_skills(dir.path(), "demo-repo");

        assert_eq!(report.skills.len(), 2, "both skills must be indexed");
        let unique_names: HashSet<&String> = report.skills.iter().map(|s| &s.name).collect();
        assert_eq!(unique_names.len(), 2, "names must stay unique per market");
        let unique_paths: HashSet<&String> = report.skills.iter().map(|s| &s.repo_path).collect();
        assert_eq!(unique_paths.len(), 2);
    }

    #[test]
    fn unusable_front_matter_names_fall_back_to_safe_names() {
        let dir = repo(&[
            ("traversal/SKILL.md", "---\nname: ../escape\n---\nbody"),
            ("separator/SKILL.md", "---\nname: a/b\n---\nbody"),
        ]);

        let report = discover_skills(dir.path(), "demo-repo");

        assert_eq!(names(&report), vec!["separator", "traversal"]);
    }

    #[test]
    fn unusable_repo_root_is_reported() {
        let dir = PathBuf::from("definitely-not-here-32");

        let report = discover_skills(&dir, "demo-repo");

        assert!(report.skills.is_empty());
        assert_eq!(report.errors.len(), 1);
    }
}
