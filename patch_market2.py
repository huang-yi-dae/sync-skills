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

text = Path('src/components/SkillMarketPanel.tsx').read_text(encoding='utf-8')

# State + effect additions
text = text.replace(
    '  const [selectedDiff, setSelectedDiff] = useState<{ update: RemoteSkillUpdate; diff: SkillDiff } | null>(null);\n  const [marketLoading, setMarketLoading] = useState(false);\n  const [skillLoading, setSkillLoading] = useState(false);\n  const [diffLoading, setDiffLoading] = useState(false);\n  const [selectedMarketId, setSelectedMarketId] = useState<number | "all">("all");\n  const [templates, setTemplates] = useState<MarketTemplate[]>([]);\n  const [marketTitles, setMarketTitles] = useState<Record<number, string>>({});\n  const [templateDescription, setTemplateDescription] = useState("");\n',
    '  const [selectedDiff, setSelectedDiff] = useState<{ update: RemoteSkillUpdate; diff: SkillDiff } | null>(null);\n  const [marketLoading, setMarketLoading] = useState(false);\n  const [skillLoading, setSkillLoading] = useState(false);\n  const [diffLoading, setDiffLoading] = useState(false);\n  const [selectedMarketId, setSelectedMarketId] = useState<number | "all">("all");\n  const [templates, setTemplates] = useState<MarketTemplate[]>([]);\n  const [marketTitles, setMarketTitles] = useState<Record<number, string>>({});\n  const [templateDescription, setTemplateDescription] = useState("");\n  const [remoteInstallations, setRemoteInstallations] = useState<api.RemoteInstallation[]>([]);\n  const [remoteLoading, setRemoteLoading] = useState(false);\n  const [remoteInstallationError, setRemoteInstallationError] = useState<string | null>(null);\n  const [filterScope, setFilterScope] = useState<"all" | "global" | `project:\${number}`>("all");\n'
)

# Loader functions
text = text.replace(
    '  async function loadRemoteSkills(marketId?: number) {\n    setSkillLoading(true);\n    try {\n      const data = await api.listRemoteSkills(marketId ?? null);\n      setRemoteSkills(data);\n    } catch (e) {\n      addToast("error", `${t("failedLoadSkills")}: ${e}`);\n    } finally {\n      setSkillLoading(false);\n    }\n  }\n',
    '  async function loadRemoteSkills(marketId?: number) {\n    setSkillLoading(true);\n    try {\n      const data = await api.listRemoteSkills(marketId ?? null);\n      setRemoteSkills(data);\n    } catch (e) {\n      addToast("error", `${t("failedLoadSkills")}: ${e}`);\n    } finally {\n      setSkillLoading(false);\n    }\n  }\n\n  async function loadRemoteInstallations(projectId?: number, marketId?: number) {\n    setRemoteLoading(true);\n    setRemoteInstallationError(null);\n    try {\n      const pid = filterScope === "global" ? 0 : filterScope.startsWith("project:") ? Number(filterScope.split(":")[1]) : projectId;\n      const data = await api.listRemoteInstallations(pid ?? null, marketId ?? null);\n      setRemoteInstallations(data);\n    } catch (e) {\n      setRemoteInstallationError(`${e}`);\n      addToast("error", `${t("failedLoadSkills")}: ${e}`);\n    } finally {\n      setRemoteLoading(false);\n    }\n  }\n'
)

# Download + sync remote skill actions remain, add remote installation handlers after syncRemoteSkillToTools.
text = text.replace(
    '  async function syncRemoteSkillToTools(skill: RemoteSkill) {\n    setSkillLoading(true);\n    try {\n      const result = await api.syncRemoteSkillToTools(skill.id);\n      if (result.errors.length > 0) {\n        addToast("error", `${skill.skill_name}: ${result.errors.join(", ")}`);\n      } else {\n        addToast("success", `${t("syncToTools")}: ${result.synced_to}`);\n      }\n      await loadRemoteSkills(skill.market_id);\n    } catch (e) {\n      addToast("error", `${t("syncToTools")} failed: ${e}`);\n    } finally {\n      setSkillLoading(false);\n    }\n  }\n\n  async function checkRemoteUpdates(marketId?: number) {',
    '  async function syncRemoteSkillToTools(skill: RemoteSkill) {\n    setSkillLoading(true);\n    try {\n      const result = await api.syncRemoteSkillToTools(skill.id);\n      if (result.errors.length > 0) {\n        addToast("error", `${skill.skill_name}: ${result.errors.join(", ")}`);\n      } else {\n        addToast("success", `${t("syncToTools")}: ${result.synced_to}`);\n      }\n      await loadRemoteSkills(skill.market_id);\n    } catch (e) {\n      addToast("error", `${t("syncToTools")} failed: ${e}`);\n    } finally {\n      setSkillLoading(false);\n    }\n  }\n\n  async function handleToggleRemoteInstallation(inst: api.RemoteInstallation, active: boolean) {\n    setRemoteLoading(true);\n    try {\n      const result = await api.toggleRemoteInstallation(inst.remoteSkillId, inst.projectId, inst.scope, active);\n      addToast("success", active ? `${t("remoteInstall")}: ${result.skillName}` : `${t("remoteUninstall")}: ${result.skillName}`);\n      await loadRemoteInstallations(inst.projectId, selectedMarketId === "all" ? undefined : Number(selectedMarketId));\n    } catch (e) {\n      addToast("error", `${active ? t("remoteInstall") : t("remoteUninstall")} failed: ${e}`);\n    } finally {\n      setRemoteLoading(false);\n    }\n  }\n\n  async function handleSyncRemoteInstallation(inst: api.RemoteInstallation) {\n    setRemoteLoading(true);\n    try {\n      const result = await api.syncRemoteInstallation(inst.remoteSkillId, inst.projectId);\n      if (result.errors.length > 0) {\n        addToast("error", `${inst.skillName}: ${result.errors.join(", ")}`);\n      } else {\n        addToast("success", `${t("syncRemoteSkillToTools")}: ${result.synced_to}`);\n      }\n    } catch (e) {\n      addToast("error", `${t("syncRemoteSkillToTools")} failed: ${e}`);\n    } finally {\n      setRemoteLoading(false);\n    }\n  }\n\n  async function handleSyncAllRemoteInstallations() {\n    setRemoteLoading(true);\n    try {\n      const pid = filterScope === "global" ? 0 : filterScope.startsWith("project:") ? Number(filterScope.split(":")[1]) : undefined;\n      const mid = selectedMarketId === "all" ? undefined : Number(selectedMarketId);\n      const result = await api.syncRemoteInstallations(pid, mid);\n      if (result.errors.length > 0) {\n        addToast("error", result.errors.join(", "));\n      } else {\n        addToast("success", `${t("remoteSyncComplete")}: ${result.synced_to}`);\n      }\n    } catch (e) {\n      addToast("error", `${t("remoteSyncComplete")} failed: ${e}`);\n    } finally {\n      setRemoteLoading(false);\n    }\n  }\n\n  async function checkRemoteUpdates(marketId?: number) {'
)

# Filtered remote installations by current filterScope + market
text = text.replace(
    '  const updateCount = updates.length;\n\n  return (',
    '  const updateCount = updates.length;\n\n  const filteredRemoteInstallations = useMemo(() => {\n    const pid = filterScope === "global" ? 0 : filterScope.startsWith("project:") ? Number(filterScope.split(":")[1]) : null;\n    const mid = selectedMarketId === "all" ? null : Number(selectedMarketId);\n    return remoteInstallations.filter((inst) => {\n      if (pid !== null && inst.projectId !== pid) return false;\n      if (mid !== null && inst.marketId !== mid) return false;\n      return true;\n    });\n  }, [remoteInstallations, filterScope, selectedMarketId]);\n\n  return ('
)

Path('src/components/SkillMarketPanel.tsx').write_text(text, encoding='utf-8', newline='')
