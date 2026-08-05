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

# Re-write App.tsx additions after imports and action bar replacements with a single pass using file rewrite from current state.
# Instead of fragile multi-pass, regenerate targeted segments from known anchors.
text = Path('src/App.tsx').read_text(encoding='utf-8')
text = text.replace('import { SkillListRow } from "./components/SkillListRow";\n', 'import { SkillListRow } from "./components/SkillListRow";\nimport type { RemoteInstallation } from "./types";\n')
text = text.replace('  const [filterTool, setFilterTool] = useState<number>(-1); // -1 = all tools\n', '  const [filterTool, setFilterTool] = useState<number>(-1); // -1 = all tools\n  const [filterMarket, setFilterMarket] = useState<number>(-1); // -1 = all markets / local only\n')
text = text.replace('  const [updatesInitialDiff, setUpdatesInitialDiff] = useState<UpdateDiffEntry | null>(null);\n  const [conflicts, setConflicts] = useState<ConflictView[]>([]);\n', '  const [updatesInitialDiff, setUpdatesInitialDiff] = useState<UpdateDiffEntry | null>(null);\n  const [conflicts, setConflicts] = useState<ConflictView[]>([]);\n  const [remoteInstallations, setRemoteInstallations] = useState<RemoteInstallation[]>([]);\n  const [remoteLoading, setRemoteLoading] = useState(false);\n')
load_conflicts = '''  async function loadConflicts() {\n    try {\n      setConflicts(await api.listConflicts(selectedProject));\n    } catch (e) {\n      addToast("error", `${t("failedResolve")}: ${e}`);\n    }\n  }\n'''
load_conflicts_new = load_conflicts + '''  async function loadRemoteInstallations() {\n    try {\n      setRemoteInstallations(await api.listRemoteInstallations(selectedProject, filterMarket));\n    } catch (e) {\n      addToast("error", `${t("failedLoadSkills")}: ${e}`);\n    } finally {\n      setRemoteLoading(false);\n    }\n  }\n'''
text = text.replace(load_conflicts, load_conflicts_new)
text = text.replace('  // Load data on mount\n  useEffect(() => {\n    loadTools();\n    loadSkills();\n    loadProjects();\n    loadSettings();\n    loadConflicts();\n  }, []);\n', '  // Load data on mount\n  useEffect(() => {\n    loadTools();\n    loadSkills();\n    loadProjects();\n    loadSettings();\n    loadConflicts();\n    loadRemoteInstallations();\n  }, []);\n')
text = text.replace('  // Reload skills and conflicts when project changes\n  useEffect(() => {\n    loadSkills();\n    loadConflicts();\n  }, [selectedProject]);\n', '  // Reload skills and conflicts when project changes\n  useEffect(() => {\n    loadSkills();\n    loadConflicts();\n  }, [selectedProject]);\n\n  useEffect(() => {\n    loadRemoteInstallations();\n  }, [selectedProject, filterMarket]);\n')
text = text.replace('  function hasUpdate(skill: SkillView): boolean {\n    return updates.some((u) => u.skill_id === skill.id);\n  }\n', '  function hasUpdate(skill: SkillView): boolean {\n    return updates.some((u) => u.skill_id === skill.id);\n  }\n\n  function isRemoteSkill(skill: SkillView): boolean {\n    return remoteInstallations.some((inst) => inst.skillName === skill.name && inst.projectId === selectedProject);\n  }\n')
market_filter_old = '''          <select\n            className="sort-select"\n            value={filterTool}\n            onChange={(e) => setFilterTool(parseInt(e.target.value, 10))}\n          >\n            <option value={-1}>{t("allTools")}</option>\n            <option value={-2}>{t("unsyncedOnly")}</option>\n            {tools.map((tool) => (\n              <option key={tool.id} value={tool.id}>{tool.name}</option>\n            ))}\n          </select>\n'''
market_filter_new = '''          <select\n            className="sort-select"\n            value={filterMarket}\n            onChange={(e) => setFilterMarket(parseInt(e.target.value, 10))}\n          >\n            <option value={-1}>{t("allMarkets")}</option>\n            {Array.from(new Set(remoteInstallations.map((item) => item.marketId))).sort((a, b) => a - b).map((marketId) => {\n              const title = remoteInstallations.find((item) => item.marketId === marketId)?.marketTitle ?? String(marketId);\n              return (\n                <option key={marketId} value={marketId}>{title}</option>\n              );\n            })}\n          </select>\n'''
text = text.replace(market_filter_old, market_filter_new)
Path('src/App.tsx').write_text(text, encoding='utf-8', newline='')
