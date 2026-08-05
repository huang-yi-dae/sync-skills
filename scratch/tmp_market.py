from pathlib import Path

path = Path('src-tauri/src/commands/market.rs')
text = path.read_text(encoding='utf-8')

lines = text.splitlines()
start_line = None
for i, line in enumerate(lines):
    if line.strip() == 'mod provider {':
        start_line = i
        break

if start_line is None:
    raise SystemExit('mod provider start not found')

brace_count = 0
end_line = None
for i in range(start_line, len(lines)):
    brace_count += lines[i].count('{')
    brace_count -= lines[i].count('}')
    if brace_count == 0:
        end_line = i
        break

if end_line is None:
    raise SystemExit('mod provider end not found')

lines = lines[:start_line] + lines[end_line+1:]
text = '\n'.join(lines)

text = text.replace(
    'provider::download_skill_to_temp(&market, &provider::meta_from_remote(&remote)?)?',
    'crate::providers::github::GitHubProvider::download_skill_to_temp(&market, &crate::market::RemoteSkillMeta { skill_name: remote.skill_name.clone(), description: remote.description.clone(), remote_url: remote.remote_url.clone() })?'
)
text = text.replace(
    'provider::download_skill_to_temp(&market, &meta)',
    'crate::providers::github::GitHubProvider::download_skill_to_temp(&market, &meta)'
)

path.write_text(text, encoding='utf-8')
print('market.rs updated')
