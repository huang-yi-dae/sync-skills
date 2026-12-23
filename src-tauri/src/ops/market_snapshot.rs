// Copyright (c) 2026 Skill Manager Contributors
// SPDX-License-Identifier: AGPL-3.0-only

//! Repository snapshot cache for the market indexer (#31).
//!
//! Pipeline: resolve the commit SHA for a branch -> download the complete
//! codeload ZIP archive for that exact SHA -> extract it into a staging
//! directory -> validate the extracted tree (a `SKILL.md` at the repository
//! root and at least one file) -> atomically move the tree into
//! `app_paths::market_cache_path()/<market_key>/<commit_sha>/`.
//!
//! Two seams keep the pipeline testable without touching the network or the
//! user's real cache directory:
//!
//! * [`MarketNetwork`] — commit resolution + archive download. Production uses
//!   [`GitHubArchiveNetwork`]; tests inject a fake.
//! * [`SnapshotStorage`] — where snapshots live on disk. Production uses
//!   [`AppPathSnapshotStorage`]; tests inject a `tempfile::TempDir` root via
//!   [`FixedSnapshotStorage`].
//!
//! A snapshot only becomes valid once download, extraction and validation all
//! succeeded: extraction happens in a staging sibling directory and the final
//! step is a rename, so a failure never leaves a usable snapshot behind.

use crate::app_paths;
use std::fs;
use std::io::{Cursor, Read};
use std::path::{Path, PathBuf};
use std::time::{SystemTime, UNIX_EPOCH};

// ==================== repo_path normalization ====================

/// Normalize a repository-relative skill path for storage.
///
/// The repository root is represented by the empty string. Paths are stored
/// with forward slashes, without a leading or trailing slash, without `.`
/// segments and without duplicated separators, so two spellings of the same
/// location (`/foo/`, `foo`, `foo//`) round-trip to one canonical value.
///
/// Returns an error for anything that would escape the repository root
/// (`..` segments), since this value later becomes a path under a cache
/// directory.
pub fn normalize_repo_path(raw: &str) -> Result<String, String> {
    let unified = raw.trim().replace('\\', "/");
    let mut segments: Vec<&str> = Vec::new();
    for segment in unified.split('/') {
        let segment = segment.trim();
        if segment.is_empty() || segment == "." {
            continue;
        }
        if segment == ".." {
            return Err(format!("repo path escapes the repository root: {raw}"));
        }
        segments.push(segment);
    }
    Ok(segments.join("/"))
}

// ==================== adapters ====================

/// Network seam: everything the snapshot pipeline needs from GitHub.
///
/// Implemented by [`GitHubArchiveNetwork`] in production and by an in-memory
/// fake in tests, so no test ever reaches the real GitHub API.
pub trait MarketNetwork: Send + Sync {
    /// Resolve the commit SHA that `branch` currently points at.
    fn resolve_commit_sha(&self, owner: &str, repo: &str, branch: &str) -> Result<String, String>;
    /// Download the complete repository archive for exactly `commit_sha`.
    fn download_archive(&self, owner: &str, repo: &str, commit_sha: &str) -> Result<Vec<u8>, String>;
}

/// Storage seam: where snapshots are written on disk.
///
/// Production points at [`app_paths::market_cache_path`]; tests point at a
/// `tempfile::TempDir` so the user's real cache is never touched.
pub trait SnapshotStorage: Send + Sync {
    /// Root directory that holds one subdirectory per market.
    fn cache_root(&self) -> Result<PathBuf, String>;
}

/// Production storage: `~/.skill-manager/cache/markets/`.
pub struct AppPathSnapshotStorage;

impl SnapshotStorage for AppPathSnapshotStorage {
    fn cache_root(&self) -> Result<PathBuf, String> {
        app_paths::market_cache_path()
    }
}

/// Storage bound to an explicit root directory. This is the test seam that
/// keeps every filesystem assertion inside a `tempfile::TempDir`, so the
/// suite never reads or writes the user's real market cache.
#[cfg(test)]
pub struct FixedSnapshotStorage {
    root: PathBuf,
}

#[cfg(test)]
impl FixedSnapshotStorage {
    pub fn new(root: impl Into<PathBuf>) -> Self {
        Self { root: root.into() }
    }
}

#[cfg(test)]
impl SnapshotStorage for FixedSnapshotStorage {
    fn cache_root(&self) -> Result<PathBuf, String> {
        Ok(self.root.clone())
    }
}

/// Production network adapter. Uses blocking `reqwest` so the pipeline stays a
/// plain synchronous function; callers run it inside `spawn_blocking`.
pub struct GitHubArchiveNetwork {
    client: reqwest::blocking::Client,
}

impl GitHubArchiveNetwork {
    pub fn from_settings() -> Result<Self, String> {
        let settings = crate::settings::Settings::load();
        let mut builder = reqwest::blocking::Client::builder()
            .user_agent("skill-manager")
            .connect_timeout(std::time::Duration::from_secs(15))
            .timeout(std::time::Duration::from_secs(180));
        if let Some(proxy) = crate::commands::market::http_proxy_from_settings(&settings) {
            builder = builder.proxy(proxy);
        }
        builder
            .build()
            .map(|client| Self { client })
            .map_err(|e| format!("failed to build market HTTP client: {e}"))
    }
}

impl MarketNetwork for GitHubArchiveNetwork {
    fn resolve_commit_sha(&self, owner: &str, repo: &str, branch: &str) -> Result<String, String> {
        let url = format!(
            "https://api.github.com/repos/{}/{}/commits?sha={}&per_page=1",
            owner, repo, branch
        );
        let response = self
            .client
            .get(&url)
            .header("Accept", "application/vnd.github+json")
            .send()
            .map_err(|e| format!("Network error: {e}"))?;
        let status = response.status();
        if !status.is_success() {
            return Err(format!(
                "HTTP {} while resolving commit for {}/{}",
                status.as_u16(),
                owner,
                repo
            ));
        }
        let body: serde_json::Value = response
            .json()
            .map_err(|e| format!("Invalid commit response: {e}"))?;
        body.get(0)
            .and_then(|entry| entry.get("sha"))
            .and_then(|sha| sha.as_str())
            .map(|sha| sha.to_string())
            .ok_or_else(|| format!("no commit found for {}/{}@{}", owner, repo, branch))
    }

    fn download_archive(&self, owner: &str, repo: &str, commit_sha: &str) -> Result<Vec<u8>, String> {
        let url = format!(
            "https://codeload.github.com/{}/{}/zip/{}",
            owner, repo, commit_sha
        );
        let response = self
            .client
            .get(&url)
            .send()
            .map_err(|e| format!("Network error: {e}"))?;
        let status = response.status();
        if !status.is_success() {
            return Err(format!(
                "HTTP {} while downloading the snapshot archive for {}/{}@{}",
                status.as_u16(),
                owner,
                repo,
                commit_sha
            ));
        }
        let bytes = response
            .bytes()
            .map_err(|e| format!("Failed to read the snapshot archive: {e}"))?;
        Ok(bytes.to_vec())
    }
}

// ==================== snapshot layout ====================

/// Stable cache key for a market (`owner--repo`).
///
/// Each half is sanitized on its own and then joined with a fixed `--`
/// separator, so the separator survives sanitizing (a run of dashes *inside* a
/// half collapses, but the market/repo boundary is always exactly two dashes).
pub fn market_key_for(owner: &str, repo: &str) -> Result<String, String> {
    let owner_key = sanitize_key(owner)?;
    let repo_key = sanitize_key(repo)?;
    Ok(format!("{}--{}", owner_key, repo_key))
}

/// Reduce an arbitrary string to a single path segment that cannot escape the
/// cache root or collide with dot-files. Empty input is rejected.
pub fn sanitize_key(raw: &str) -> Result<String, String> {
    let mut out = String::with_capacity(raw.len());
    let mut last_dash = false;
    for ch in raw.chars() {
        let ch = ch.to_ascii_lowercase();
        if ch.is_ascii_alphanumeric() || ch == '_' || ch == '.' {
            out.push(ch);
            last_dash = false;
        } else if !last_dash {
            out.push('-');
            last_dash = true;
        }
    }
    let trimmed: String = out
        .trim_matches(|c| c == '-' || c == '.')
        .to_string();
    if trimmed.is_empty() {
        return Err(format!("cannot derive a cache key from {raw:?}"));
    }
    Ok(trimmed)
}

/// Validate an already-derived cache key (see [`market_key_for`]).
///
/// `materialize` accepts the key as-is instead of sanitizing it again, so the
/// `--` market/repo separator survives; anything that is not a single safe
/// path segment is rejected instead.
fn validate_key_segment(key: &str) -> Result<String, String> {
    let trimmed = key.trim();
    if trimmed.is_empty() || trimmed == "." || trimmed == ".." || trimmed.starts_with('.') {
        return Err(format!("not a usable market cache key: {key:?}"));
    }
    if trimmed
        .chars()
        .any(|c| c == '/' || c == '\\' || c == ':' || c.is_control())
    {
        return Err(format!("not a usable market cache key: {key:?}"));
    }
    Ok(trimmed.to_string())
}

/// Accept only hex commit-ish identifiers, so a hostile or broken API response
/// can never inject a path separator into the cache layout.
fn validate_commit_sha(raw: &str) -> Result<String, String> {
    let sha = raw.trim();
    if !(7..=64).contains(&sha.len()) || !sha.chars().all(|c| c.is_ascii_hexdigit()) {
        return Err(format!("not a usable commit SHA: {raw:?}"));
    }
    Ok(sha.to_ascii_lowercase())
}

// ==================== validation ====================

/// Validate an extracted repository tree.
///
/// Returns the number of files in the tree. A tree without a `SKILL.md` at its
/// root, or a tree with no files at all, is not a usable root-skill snapshot.
pub fn validate_snapshot(repo_root: &Path) -> Result<usize, String> {
    if !repo_root.is_dir() {
        return Err(format!(
            "snapshot root is not a directory: {}",
            repo_root.display()
        ));
    }
    let skill_md = repo_root.join("SKILL.md");
    if !skill_md.is_file() {
        return Err(format!(
            "snapshot has no SKILL.md at the repository root: {}",
            repo_root.display()
        ));
    }
    let files = count_files(repo_root)?;
    if files == 0 {
        return Err(format!("snapshot is empty: {}", repo_root.display()));
    }
    Ok(files)
}

/// Validate an extracted tree for a repository whose skills may live in nested
/// directories (#32).
///
/// Such a repository does not have to carry a `SKILL.md` at its root: the
/// recursive scan in [`crate::ops::market_discovery`] finds skills anywhere
/// below it. This variant therefore only requires a readable, non-empty tree, so
/// a *download/extraction* problem stays distinct from a *content* problem — a
/// repository that simply contains no skill is reported by the scan as
/// "no skill found", not as an invalid snapshot.
pub fn validate_snapshot_tree(repo_root: &Path) -> Result<usize, String> {
    if !repo_root.is_dir() {
        return Err(format!(
            "snapshot root is not a directory: {}",
            repo_root.display()
        ));
    }
    let files = count_files(repo_root)?;
    if files == 0 {
        return Err(format!("snapshot is empty: {}", repo_root.display()));
    }
    Ok(files)
}

/// The validation step applied to an extracted repository tree.
pub type SnapshotValidator = fn(&Path) -> Result<usize, String>;

fn count_files(dir: &Path) -> Result<usize, String> {
    let mut count = 0usize;
    let entries = fs::read_dir(dir).map_err(|e| format!("failed to read {}: {e}", dir.display()))?;
    for entry in entries {
        let entry = entry.map_err(|e| format!("directory entry error in {}: {e}", dir.display()))?;
        let file_type = entry
            .file_type()
            .map_err(|e| format!("failed to stat {}: {e}", entry.path().display()))?;
        if file_type.is_dir() {
            count += count_files(&entry.path())?;
        } else if file_type.is_file() {
            count += 1;
        }
    }
    Ok(count)
}

// ==================== extraction ====================

/// Extract a ZIP archive into `dest`, returning the number of files written.
///
/// Every entry is read to completion and its byte count checked against the
/// size declared in the archive, so a truncated or corrupt download cannot
/// silently produce a partial tree. Entries whose name escapes `dest` are
/// rejected outright.
pub fn extract_zip(bytes: &[u8], dest: &Path) -> Result<usize, String> {
    let mut archive = zip::ZipArchive::new(Cursor::new(bytes))
        .map_err(|e| format!("invalid zip archive: {e}"))?;
    fs::create_dir_all(dest).map_err(|e| format!("failed to create {}: {e}", dest.display()))?;

    let mut files = 0usize;
    for index in 0..archive.len() {
        let mut entry = archive
            .by_index(index)
            .map_err(|e| format!("zip entry #{index}: {e}"))?;
        let entry_name = entry.name().to_string();
        let relative = entry
            .enclosed_name()
            .ok_or_else(|| format!("zip entry escapes the archive root: {entry_name}"))?;
        let out_path = dest.join(&relative);

        if entry.is_dir() {
            fs::create_dir_all(&out_path)
                .map_err(|e| format!("failed to create {}: {e}", out_path.display()))?;
            continue;
        }

        let declared = entry.size();
        if let Some(parent) = out_path.parent() {
            fs::create_dir_all(parent)
                .map_err(|e| format!("failed to create {}: {e}", parent.display()))?;
        }
        let mut buffer = Vec::with_capacity(declared.min(8 * 1024 * 1024) as usize);
        entry
            .read_to_end(&mut buffer)
            .map_err(|e| format!("zip entry {entry_name}: {e}"))?;
        if buffer.len() as u64 != declared {
            return Err(format!(
                "zip entry {entry_name}: declared {declared} bytes but read {}",
                buffer.len()
            ));
        }
        fs::write(&out_path, &buffer)
            .map_err(|e| format!("failed to write {}: {e}", out_path.display()))?;
        files += 1;
    }

    if files == 0 {
        return Err("archive contained no files".to_string());
    }
    Ok(files)
}

/// GitHub wraps the repository in a single `{repo}-{sha}/` directory. Prefer
/// that directory; fall back to the extraction root when the archive is not
/// wrapped, so both shapes validate the same way.
fn locate_repo_root(unpacked: &Path) -> Result<PathBuf, String> {
    let mut dirs = Vec::new();
    let mut loose_files = 0usize;
    let entries = fs::read_dir(unpacked)
        .map_err(|e| format!("failed to read {}: {e}", unpacked.display()))?;
    for entry in entries {
        let entry = entry.map_err(|e| format!("directory entry error in {}: {e}", unpacked.display()))?;
        let file_type = entry
            .file_type()
            .map_err(|e| format!("failed to stat {}: {e}", entry.path().display()))?;
        if file_type.is_dir() {
            dirs.push(entry.path());
        } else {
            loose_files += 1;
        }
    }
    match (dirs.len(), loose_files) {
        (1, 0) => Ok(dirs.remove(0)),
        _ => Ok(unpacked.to_path_buf()),
    }
}

// ==================== pipeline ====================

/// One repository snapshot to materialize.
pub struct SnapshotRequest<'a> {
    pub owner: &'a str,
    pub repo: &'a str,
    pub branch: &'a str,
    /// Cache key for the market, see [`market_key_for`].
    pub market_key: &'a str,
}

/// A snapshot that passed download, extraction and validation.
#[derive(Debug, Clone)]
pub struct VerifiedSnapshot {
    pub commit_sha: String,
    pub market_key: String,
    /// Directory holding the repository tree (`SKILL.md` lives here).
    pub root: PathBuf,
    pub file_count: usize,
}

/// Download, extract, validate and publish one snapshot.
///
/// On any failure the staging directory is removed and no snapshot directory
/// is created, so callers can treat "returns Ok" as "a complete snapshot now
/// exists on disk".
pub fn materialize(
    network: &dyn MarketNetwork,
    storage: &dyn SnapshotStorage,
    request: &SnapshotRequest,
) -> Result<VerifiedSnapshot, String> {
    materialize_with(network, storage, request, validate_snapshot)
}

/// Download, extract, validate and publish one snapshot for a repository whose
/// skills may live at any depth (#32).
///
/// Same pipeline as [`materialize`]; only the validation step differs: a nested
/// repository is accepted without a root `SKILL.md` (see
/// [`validate_snapshot_tree`]). Extraction still happens in staging and is
/// published by rename, so a failure never leaves a usable snapshot behind.
pub fn materialize_tree(
    network: &dyn MarketNetwork,
    storage: &dyn SnapshotStorage,
    request: &SnapshotRequest,
) -> Result<VerifiedSnapshot, String> {
    materialize_with(network, storage, request, validate_snapshot_tree)
}

fn materialize_with(
    network: &dyn MarketNetwork,
    storage: &dyn SnapshotStorage,
    request: &SnapshotRequest,
    validate: SnapshotValidator,
) -> Result<VerifiedSnapshot, String> {
    let cache_root = storage.cache_root()?;
    let commit_sha = validate_commit_sha(&network.resolve_commit_sha(
        request.owner,
        request.repo,
        request.branch,
    )?)?;
    let market_key = validate_key_segment(request.market_key)?;

    let market_dir = cache_root.join(&market_key);
    fs::create_dir_all(&market_dir)
        .map_err(|e| format!("failed to create snapshot market dir {}: {e}", market_dir.display()))?;

    let final_dir = market_dir.join(&commit_sha);
    let staging = market_dir.join(format!(".staging-{}-{}", commit_sha, unique_suffix()));
    fs::create_dir_all(&staging)
        .map_err(|e| format!("failed to create snapshot staging dir {}: {e}", staging.display()))?;

    let outcome = publish_into(network, request, &commit_sha, &staging, &final_dir, validate);
    // Staging is scratch space either way; a failed run leaves nothing valid.
    let _ = fs::remove_dir_all(&staging);
    let (root, file_count) = outcome?;

    Ok(VerifiedSnapshot {
        commit_sha,
        market_key,
        root,
        file_count,
    })
}

fn publish_into(
    network: &dyn MarketNetwork,
    request: &SnapshotRequest,
    commit_sha: &str,
    staging: &Path,
    final_dir: &Path,
    validate: SnapshotValidator,
) -> Result<(PathBuf, usize), String> {
    let archive = network.download_archive(request.owner, request.repo, commit_sha)?;
    if archive.is_empty() {
        return Err(format!(
            "empty archive for {}/{}@{commit_sha}",
            request.owner, request.repo
        ));
    }

    let unpacked = staging.join("unpacked");
    fs::create_dir_all(&unpacked)
        .map_err(|e| format!("failed to create {}: {e}", unpacked.display()))?;
    extract_zip(&archive, &unpacked)?;

    let repo_root = locate_repo_root(&unpacked)?;
    let file_count = validate(&repo_root)?;

    if final_dir.exists() {
        fs::remove_dir_all(final_dir)
            .map_err(|e| format!("failed to replace snapshot {}: {e}", final_dir.display()))?;
    }
    fs::rename(&repo_root, final_dir).map_err(|e| {
        format!(
            "failed to publish snapshot {} -> {}: {e}",
            repo_root.display(),
            final_dir.display()
        )
    })?;

    Ok((final_dir.to_path_buf(), file_count))
}

fn unique_suffix() -> String {
    let nanos = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_nanos())
        .unwrap_or(0);
    format!("{}-{}", std::process::id(), nanos)
}

// ==================== tests ====================
//
// Every test drives the pipeline through the two injected seams, so the suite
// never resolves a real commit, downloads from GitHub, or writes outside a
// `tempfile::TempDir`.

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Write;
    use tempfile::tempdir;

    const SHA: &str = "0123456789abcdef0123456789abcdef01234567";

    struct FakeNetwork {
        sha: Result<String, String>,
        archive: Result<Vec<u8>, String>,
    }

    impl FakeNetwork {
        fn with_archive(archive: Vec<u8>) -> Self {
            Self {
                sha: Ok(SHA.to_string()),
                archive: Ok(archive),
            }
        }

        fn with_sha(sha: &str, archive: Vec<u8>) -> Self {
            Self {
                sha: Ok(sha.to_string()),
                archive: Ok(archive),
            }
        }
    }

    impl MarketNetwork for FakeNetwork {
        fn resolve_commit_sha(
            &self,
            _owner: &str,
            _repo: &str,
            _branch: &str,
        ) -> Result<String, String> {
            self.sha.clone()
        }

        fn download_archive(
            &self,
            _owner: &str,
            _repo: &str,
            _commit_sha: &str,
        ) -> Result<Vec<u8>, String> {
            self.archive.clone()
        }
    }

    fn zip_bytes(entries: &[(&str, &str)]) -> Vec<u8> {
        let mut writer = zip::ZipWriter::new(Cursor::new(Vec::new()));
        for (name, body) in entries {
            writer
                .start_file(*name, zip::write::SimpleFileOptions::default())
                .expect("zip entry");
            writer.write_all(body.as_bytes()).expect("zip write");
        }
        writer.finish().expect("zip finish").into_inner()
    }

    fn snapshot_request<'a>(market_key: &'a str) -> SnapshotRequest<'a> {
        SnapshotRequest {
            owner: "owner",
            repo: "repo",
            branch: "main",
            market_key,
        }
    }

    // ---------- repo_path normalization (AC3) ----------

    #[test]
    fn repo_path_root_spellings_normalize_to_empty() {
        for raw in ["", "/", "//", ".", "./", "  "] {
            assert_eq!(
                normalize_repo_path(raw).unwrap(),
                "",
                "{raw:?} must normalize to the empty root path"
            );
        }
        assert!(normalize_repo_path("/").unwrap().is_empty());
    }

    #[test]
    fn repo_path_normalizes_separators_and_slashes() {
        assert_eq!(normalize_repo_path("foo").unwrap(), "foo");
        assert_eq!(normalize_repo_path("/foo/").unwrap(), "foo");
        assert_eq!(normalize_repo_path("foo//bar/").unwrap(), "foo/bar");
        assert_eq!(normalize_repo_path("foo\\bar").unwrap(), "foo/bar");
        assert_eq!(normalize_repo_path("./foo/./bar").unwrap(), "foo/bar");
        assert!(!normalize_repo_path("foo").unwrap().is_empty());
    }

    #[test]
    fn repo_path_rejects_parent_escape() {
        assert!(normalize_repo_path("../etc").is_err());
        assert!(normalize_repo_path("foo/../bar").is_err());
        assert!(normalize_repo_path("foo/..").is_err());
    }

    // ---------- snapshot layout keys ----------

    #[test]
    fn market_key_is_stable_single_segment() {
        assert_eq!(market_key_for("karpathy", "skill").unwrap(), "karpathy--skill");
        assert_eq!(market_key_for(" Owner ", "Re po").unwrap(), "owner--re-po");
        assert!(sanitize_key("..").is_err());
        assert!(sanitize_key("").is_err());
        // Never produces a path separator or a leading dot.
        let key = market_key_for("a/b", "../c").unwrap();
        assert!(!key.contains('/') && !key.contains(".."));
        assert!(key.starts_with("a-b"));
    }

    // ---------- extraction ----------

    #[test]
    fn extract_zip_writes_every_entry() {
        let dir = tempdir().unwrap();
        let dest = dir.path().join("out");
        let archive = zip_bytes(&[
            ("repo-abc/SKILL.md", "# skill"),
            ("repo-abc/nested/aux.md", "aux"),
        ]);

        let files = extract_zip(&archive, &dest).unwrap();

        assert_eq!(files, 2);
        assert_eq!(
            fs::read_to_string(dest.join("repo-abc").join("SKILL.md")).unwrap(),
            "# skill"
        );
        assert_eq!(
            fs::read_to_string(dest.join("repo-abc").join("nested").join("aux.md")).unwrap(),
            "aux"
        );
    }

    #[test]
    fn extract_zip_rejects_truncated_archive() {
        let dir = tempdir().unwrap();
        let archive = zip_bytes(&[("repo-abc/SKILL.md", "# skill")]);
        let truncated = &archive[..archive.len() / 2];

        let error = extract_zip(truncated, &dir.path().join("out")).unwrap_err();

        assert!(!error.is_empty(), "a truncated archive must surface an error");
    }

    #[test]
    fn extract_zip_rejects_path_traversal() {
        let dir = tempdir().unwrap();
        let dest = dir.path().join("out");
        let archive = zip_bytes(&[("../escape.txt", "nope")]);

        assert!(extract_zip(&archive, &dest).is_err());
    }

    // ---------- validation ----------

    #[test]
    fn validate_snapshot_requires_skill_md_at_root() {
        let dir = tempdir().unwrap();
        let root = dir.path().join("repo");
        fs::create_dir_all(root.join("skills")).unwrap();
        fs::write(root.join("skills").join("SKILL.md"), "# nested").unwrap();

        let error = validate_snapshot(&root).unwrap_err();
        assert!(error.contains("SKILL.md"), "unexpected error: {error}");

        fs::write(root.join("SKILL.md"), "# root").unwrap();
        assert_eq!(validate_snapshot(&root).unwrap(), 2);
    }

    // ---------- pipeline (AC1 / AC2 / AC4 / AC5) ----------

    #[test]
    fn materialize_publishes_complete_snapshot_under_market_and_sha() {
        let dir = tempdir().unwrap();
        let storage = FixedSnapshotStorage::new(dir.path());
        let archive = zip_bytes(&[
            ("repo-abc/SKILL.md", "---\nname: demo\n---\nbody"),
            ("repo-abc/aux.md", "aux"),
        ]);

        let snapshot = materialize(
            &FakeNetwork::with_archive(archive),
            &storage,
            &snapshot_request("owner--repo"),
        )
        .unwrap();

        assert_eq!(snapshot.commit_sha, SHA);
        assert_eq!(snapshot.market_key, "owner--repo");
        assert_eq!(snapshot.file_count, 2);
        assert_eq!(
            snapshot.root,
            dir.path().join("owner--repo").join(SHA),
            "snapshot must live at <cache>/<market>/<commit sha>"
        );
        assert!(snapshot.root.join("SKILL.md").is_file());
        assert!(snapshot.root.join("aux.md").is_file());
        // The wrapper directory from the GitHub archive is not nested again.
        assert!(!snapshot.root.join("repo-abc").exists());
    }

    #[test]
    fn materialize_rejects_archive_without_root_skill_md() {
        let dir = tempdir().unwrap();
        let storage = FixedSnapshotStorage::new(dir.path());
        let archive = zip_bytes(&[("repo-abc/README.md", "no skill here")]);

        let error = materialize(
            &FakeNetwork::with_archive(archive),
            &storage,
            &snapshot_request("owner--repo"),
        )
        .unwrap_err();

        assert!(error.contains("SKILL.md"), "unexpected error: {error}");
        assert!(
            !dir.path().join("owner--repo").join(SHA).exists(),
            "an unvalidated archive must not become a snapshot"
        );
        assert_eq!(
            fs::read_dir(dir.path().join("owner--repo")).unwrap().count(),
            0,
            "failed runs must not leave staging directories behind"
        );
    }

    #[test]
    fn materialize_rejects_failed_download() {
        let dir = tempdir().unwrap();
        let storage = FixedSnapshotStorage::new(dir.path());
        let network = FakeNetwork {
            sha: Ok(SHA.to_string()),
            archive: Err("HTTP 404".to_string()),
        };

        let error = materialize(&network, &storage, &snapshot_request("owner--repo")).unwrap_err();

        assert!(error.contains("404"), "unexpected error: {error}");
        assert!(!dir.path().join("owner--repo").join(SHA).exists());
    }

    #[test]
    fn materialize_rejects_empty_archive() {
        let dir = tempdir().unwrap();
        let storage = FixedSnapshotStorage::new(dir.path());

        let error = materialize(
            &FakeNetwork::with_archive(Vec::new()),
            &storage,
            &snapshot_request("owner--repo"),
        )
        .unwrap_err();

        assert!(error.contains("empty archive"), "unexpected error: {error}");
        assert!(!dir.path().join("owner--repo").join(SHA).exists());
    }

    #[test]
    fn materialize_rejects_unusable_commit_sha() {
        let dir = tempdir().unwrap();
        let storage = FixedSnapshotStorage::new(dir.path());
        let archive = zip_bytes(&[("repo-abc/SKILL.md", "# skill")]);

        // A SHA that could escape the cache layout must be refused before any
        // directory is derived from it.
        let error = materialize(
            &FakeNetwork::with_sha("../../etc", archive.clone()),
            &storage,
            &snapshot_request("owner--repo"),
        )
        .unwrap_err();
        assert!(error.contains("commit SHA"), "unexpected error: {error}");

        let error = materialize(
            &FakeNetwork::with_sha("", archive),
            &storage,
            &snapshot_request("owner--repo"),
        )
        .unwrap_err();
        assert!(error.contains("commit SHA"), "unexpected error: {error}");
    }

    #[test]
    fn materialize_replaces_previous_snapshot_for_same_sha() {
        let dir = tempdir().unwrap();
        let storage = FixedSnapshotStorage::new(dir.path());
        let request = snapshot_request("owner--repo");

        let first = zip_bytes(&[("repo-a/SKILL.md", "# v1"), ("repo-a/stale.md", "stale")]);
        materialize(&FakeNetwork::with_archive(first), &storage, &request).unwrap();

        let second = zip_bytes(&[("repo-a/SKILL.md", "# v2")]);
        let snapshot = materialize(&FakeNetwork::with_archive(second), &storage, &request).unwrap();

        assert_eq!(
            fs::read_to_string(snapshot.root.join("SKILL.md")).unwrap(),
            "# v2"
        );
        assert!(
            !snapshot.root.join("stale.md").exists(),
            "re-publishing a snapshot must not keep stale files"
        );
    }
}
