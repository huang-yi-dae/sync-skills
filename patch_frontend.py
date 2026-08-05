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

edit('src/App.tsx', [
    (b'import { SkillListRow } from "./components/SkillListRow";\n',
     b'import { SkillListRow } from "./components/SkillListRow";\nimport type { RemoteInstallation } from "./types";\n'),
    (b'  const [filterTool, setFilterTool] = useState<number>(-1); // -1 = all tools\n',
     b'  const [filterTool, setFilterTool] = useState<number>(-1); // -1 = all tools\n  const [filterMarket, setFilterMarket] = useState<number>(-1); // -1 = all markets / local only\n'),
    (b'  const [updatesInitialDiff, setUpdatesInitialDiff] = useState<UpdateDiffEntry | null>(null);\n  const [conflicts, setConflicts] = useState<ConflictView[]>([]);\n',
     b'  const [updatesInitialDiff, setUpdatesInitialDiff] = useState<UpdateDiffEntry | null>(null);\n  const [conflicts, setConflicts] = useState<ConflictView[]>([]);\n  const [remoteInstallations, setRemoteInstallations] = useState<RemoteInstallation[]>([]);\n  const [remoteLoading, setRemoteLoading] = useState(false);\n'),
    (b'  async function loadConflicts() {\n    try {\n      setConflicts(await api.listConflicts(selectedProject));\n    } catch (e) {\n      addToast("error", `${t("failedResolve")}: ${e}`);\n    }\n  }\n',
     b'  async function loadConflicts() {\n    try {\n      setConflicts(await api.listConflicts(selectedProject));\n    } catch (e) {\n      addToast("error", `${t("failedResolve")}: ${e}`);\n    }\n  }\n\n  async function loadRemoteInstallations() {\n    try {\n      setRemoteInstallations(await api.listRemoteInstallations(selectedProject, filterMarket));\n    } catch (e) {\n      addToast("error", `${t("failedLoadSkills")}: ${e}`);\n    } finally {\n      setRemoteLoading(false);\n    }\n  }\n'),
    (b'  // Load data on mount\n  useEffect(() => {\n    loadTools();\n    loadSkills();\n    loadProjects();\n    loadSettings();\n    loadConflicts();\n  }, []);\n',
     b'  // Load data on mount\n  useEffect(() => {\n    loadTools();\n    loadSkills();\n    loadProjects();\n    loadSettings();\n    loadConflicts();\n    loadRemoteInstallations();\n  }, []);\n'),
    (b'  // Reload skills and conflicts when project changes\n  useEffect(() => {\n    loadSkills();\n    loadConflicts();\n  }, [selectedProject]);\n',
     b'  // Reload skills and conflicts when project changes\n  useEffect(() => {\n    loadSkills();\n    loadConflicts();\n  }, [selectedProject]);\n\n  useEffect(() => {\n    loadRemoteInstallations();\n  }, [selectedProject, filterMarket]);\n'),
    (b'  function hasUpdate(skill: SkillView): boolean {\n    return updates.some((u) => u.skill_id === skill.id);\n  }\n',
     b'  function hasUpdate(skill: SkillView): boolean {\n    return updates.some((u) => u.skill_id === skill.id);\n  }\n\n  function isRemoteSkill(skill: SkillView): boolean {\n    return remoteInstallations.some((inst) => inst.skillName === skill.name && inst.projectId === selectedProject);\n  }\n'),
    (b'          <select\n            className="sort-select"\n            value={filterTool}\n            onChange={(e) => setFilterTool(parseInt(e.target.value, 10))}\n          >\n            <option value={-1}>{t("allTools")}</option>\n            <option value={-2}>{t("unsyncedOnly")}</option>\n            {tools.map((tool) => (\n              <option key={tool.id} value={tool.id}>{tool.name}</option>\n            ))}\n          </select>\n',
     b'          <select\n            className="sort-select"\n            value={filterMarket}\n            onChange={(e) => setFilterMarket(parseInt(e.target.value, 10))}\n          >\n            <option value={-1}>{t("allMarkets")}</option>\n            {Array.from(new Set(remoteInstallations.map((item) => item.marketId))).sort((a, b) => a - b).map((marketId) => {\n              const title = remoteInstallations.find((item) => item.marketId === marketId)?.marketTitle ?? String(marketId);\n              return (\n                <option key={marketId} value={marketId}>{title}</option>\n              );\n            })}\n          </select>\n')
])

# The rest of App.tsx edits need simpler replacements after the first patch.
# We will do them in a second edit pass once the first replacement succeeds.
Path('src/App.tsx').touch()
