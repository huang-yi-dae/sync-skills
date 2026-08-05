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
    p.write_bytes(data)

edit('src-tauri/src/commands/remote_skills.rs', [
    (b"    if synced_to > 0 || ssot_target.exists() {\n        if let Ok(new_content_hash) = crate::hash::compute_content_hash(&ssot_target) {\n            let skill_md = ssot_target.join(\"SKILL.md\");\n            let new_core_hash = crate::hash::compute_core_hash(&skill_md).unwrap_or_default();\n            if let Ok(skill) = db.get_skill_by_name_and_project(&skill_name, project_id) {\n                let _ = db.update_skill_hashes(skill.id, &new_content_hash, &new_core_hash);\n                let _ = db.update_skill_source_path(skill.id, &ssot_target.to_string_lossy().to_string());\n            } else {\n                let _ = db.upsert_skill(&skill_name, None, &ssot_target.to_string_lossy().to_string(), &new_content_hash, &new_core_hash, project_id);\n            }\n        }\n    }\n", b"")
])
