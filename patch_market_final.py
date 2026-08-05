import sys
sys.stdout.reconfigure(encoding='utf-8')
from pathlib import Path

path = Path('src/components/SkillMarketPanel.tsx')
lines = path.read_text(encoding='utf-8').splitlines()

# Exact anchor line numbers from original file (1-based)
assert lines[23] == 'export default function SkillMarketPanel({ t, addToast }: Props) {', lines[23]
assert lines[41] == '  useEffect(() => {', lines[41]
assert lines[51] == '  async function loadRemoteSkills(marketId?: number) {', lines[51]
assert lines[62] == '  async function checkRemoteUpdates(marketId?: number) {', lines[62]
assert lines[75] == '  const updateCount = updates.length;', lines[75]
assert lines[188] == '      {selectedDiff && (', lines[188]

lines[23] = 'export default function SkillMarketPanel({ t, addToast, projects }: Props) {'
lines.insert(24, '  const [remoteInstallations, setRemoteInstallations] = useState<api.RemoteInstallation[]>([]);')
lines.insert(25, '  const [remoteLoading, setRemoteLoading] = useState(false);')
lines.insert(26, '  const [remoteInstallationError, setRemoteInstallationError] = useState<string | null>(null);')
lines.insert(27, '  const [filterScope, setFilterScope] = useState<"all" | "global" | `project:${number}`>("all");')
lines.insert(28, '')

new_use_effect = '''  useEffect(() => {
    loadMarkets();
    api.listMarketTemplates().then(setTemplates).catch(() => {});

    const saved = localStorage.getItem("skillMarketSelectedTemplate");
    if (saved && BUILTIN_MARKET_IDS.has(saved)) {
      setMarketTemplateId(saved);
    }
  }, []);

  useEffect(() => {
    if (activeTab !== "skills") return;
    const pid = filterScope === "global" ? 0 : filterScope.startsWith("project:") ? Number(filterScope.split(":")[1]) : undefined;
    const mid = selectedMarketId === "all" ? undefined : Number(selectedMarketId);
    loadRemoteInstallations(pid, mid);
  }, [activeTab, filterScope, selectedMarketId]);'''
lines[41:53] = new_use_effect.splitlines()

new_load_remote = '''  async function loadRemoteSkills(marketId?: number) {
    setSkillLoading(true);
    try {
      const data = await api.listRemoteSkills(marketId ?? null);
      setRemoteSkills(data);
    } catch (e) {
      addToast("error", `${t("failedLoadSkills")}: ${e}`);
    } finally {
      setSkillLoading(false);
    }
  }

  async function loadRemoteInstallations(projectId?: number, marketId?: number) {
    setRemoteLoading(true);
    setRemoteInstallationError(null);
    try {
      const pid = filterScope === "global" ? 0 : filterScope.startsWith("project:") ? Number(filterScope.split(":")[1]) : projectId;
      const data = await api.listRemoteInstallations(pid ?? null, marketId ?? null);
      setRemoteInstallations(data);
    } catch (e) {
      setRemoteInstallationError(`${e}`);
      addToast("error", `${t("failedLoadSkills")}: ${e}`);
    } finally {
      setRemoteLoading(false);
    }
  }'''
lines[51:63] = new_load_remote.splitlines()

new_handlers = '''  async function handleToggleRemoteInstallation(inst: api.RemoteInstallation, active: boolean) {
    setRemoteLoading(true);
    try {
      const result = await api.toggleRemoteInstallation(inst.remoteSkillId, inst.projectId, inst.scope, active);
      addToast("success", active ? `${t("remoteInstall")}: ${result.skillName}` : `${t("remoteUninstall")}: ${result.skillName}`);
      await loadRemoteInstallations(inst.projectId, selectedMarketId === "all" ? undefined : Number(selectedMarketId));
    } catch (e) {
      addToast("error", `${active ? t("remoteInstall") : t("remoteUninstall")} failed: ${e}`);
    } finally {
      setRemoteLoading(false);
    }
  }

  async function handleSyncRemoteInstallation(inst: api.RemoteInstallation) {
    setRemoteLoading(true);
    try {
      const result = await api.syncRemoteInstallation(inst.remoteSkillId, inst.projectId);
      if (result.errors.length > 0) {
        addToast("error", `${inst.skillName}: ${result.errors.join(", ")}`);
      } else {
        addToast("success", `${t("syncRemoteSkillToTools")}: ${result.synced_to}`);
      }
    } catch (e) {
      addToast("error", `${t("syncRemoteSkillToTools")} failed: ${e}`);
    } finally {
      setRemoteLoading(false);
    }
  }

  async function handleSyncAllRemoteInstallations() {
    setRemoteLoading(true);
    try {
      const pid = filterScope === "global" ? 0 : filterScope.startsWith("project:") ? Number(filterScope.split(":")[1]) : undefined;
      const mid = selectedMarketId === "all" ? undefined : Number(selectedMarketId);
      const result = await api.syncRemoteInstallations(pid, mid);
      if (result.errors.length > 0) {
        addToast("error", result.errors.join(", "));
      } else {
        addToast("success", `${t("remoteSyncComplete")}: ${result.synced_to}`);
      }
    } catch (e) {
      addToast("error", `${t("remoteSyncComplete")} failed: ${e}`);
    } finally {
      setRemoteLoading(false);
    }
  }

  async function checkRemoteUpdates(marketId?: number) {'''
lines[62:76] = new_handlers.splitlines()

filtered_remote = '''  const filteredRemoteInstallations = useMemo(() => {
    const pid = filterScope === "global" ? 0 : filterScope.startsWith("project:") ? Number(filterScope.split(":")[1]) : null;
    const mid = selectedMarketId === "all" ? null : Number(selectedMarketId);
    return remoteInstallations.filter((inst) => {
      if (pid !== null && inst.projectId !== pid) return false;
      if (mid !== null && inst.marketId !== mid) return false;
      return true;
    });
  }, [remoteInstallations, filterScope, selectedMarketId]);

  return ('''
lines[75:77] = filtered_remote.splitlines()

old_skills_block = '''      {activeTab === "skills" && (
        <>
          <div className="action-bar">
            <select
              className="sort-select"
              value={filterScope}
              onChange={(e) => {
                const value = e.target.value;
                setFilterScope(value);
                if (value === "all") {
                  loadRemoteInstallations(undefined, selectedMarketId === "all" ? undefined : Number(selectedMarketId));
                } else if (value.startsWith("project:")) {
                  const pid = Number(value.split(":")[1]);
                  loadRemoteInstallations(pid, selectedMarketId === "all" ? undefined : Number(selectedMarketId));
                } else {
                  loadRemoteInstallations(0, selectedMarketId === "all" ? undefined : Number(selectedMarketId));
                }
              }}
            >
              <option value="all">{t("remoteScopeGlobal")} / {t("allMarkets")}</option>
              <option value="global">{t("remoteScopeGlobal")}</option>
              {projects.map((project) => (
                <option key={project.id} value={`project:${project.id}`}>{project.name}</option>
              ))}
            </select>
            <select
              className="sort-select"
              value={selectedMarketId}
              onChange={(e) => {
                const value = e.target.value;
                const next = value === "all" ? "all" : Number(value);
                setSelectedMarketId(next);
                loadRemoteSkills(next === "all" ? undefined : Number(next));
                loadRemoteInstallations(filterScope === "all" ? undefined : filterScope.startsWith("project:") ? Number(filterScope.split(":")[1]) : 0, next === "all" ? undefined : Number(next));
              }}
            >
              <option value="all">{t("allMarkets")}</option>
              {markets.map((market) => (
                <option key={market.id} value={market.id}>{market.owner}/{market.name}</option>
              ))}
            </select>
            <button className="btn btn-secondary" onClick={() => loadRemoteSkills(selectedMarketId === "all" ? undefined : Number(selectedMarketId))} disabled={skillLoading}>
              {t("refresh")}
            </button>
            <button className="btn btn-secondary" onClick={handleSyncAllRemoteInstallations} disabled={remoteLoading || skillLoading}>
              {t("remoteSyncAll")}
            </button>
          </div>

          <div className="section">
            <h3 className="section-title">{t("remoteManagement")}</h3>
            {remoteInstallationError ? (
              <div className="empty-state">{remoteInstallationError}</div>
            ) : filteredRemoteInstallations.length === 0 ? (
              <div className="empty-state">{t("noMatch")}</div>
            ) : (
              <div className="skill-list">
                <table className="skill-table">
                  <thead>
                    <tr>
                      <th>{t("skills")}</th>
                      <th>{t("remoteUrl")}</th>
                      <th>{t("market")}</th>
                      <th>{t("remoteScope")}</th>
                      <th>{t("remoteInstalled")}</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredRemoteInstallations.map((inst) => (
                      <tr key={`${inst.id}-${inst.scope}`}>
                        <td>{inst.skillName}</td>
                        <td>{inst.remoteUrl}</td>
                        <td>{inst.marketTitle}</td>
                        <td>{inst.scope === "global" ? t("remoteScopeGlobal") : t("remoteScopeProject")}</td>
                        <td>{inst.installedAt ? t("remoteInstalledHere") : t("remoteNotInstalledHere")}</td>
                        <td>
                          <button className="btn btn-small btn-secondary" onClick={() => handleToggleRemoteInstallation(inst, inst.scope === "global")} disabled={remoteLoading}>
                            {inst.scope === "global" ? t("remoteUninstall") : t("remoteInstall")}
                          </button>
                          <button className="btn btn-small btn-secondary" onClick={() => handleSyncRemoteInstallation(inst)} disabled={remoteLoading}>
                            {t("syncRemoteSkillToTools")}
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <div className="section">
            <h3 className="section-title">{t("checkRemoteUpdates")}</h3>
            <div className="action-bar">
              <select
                className="sort-select"
                value={selectedMarketId}
                onChange={(e) => {
                  const value = e.target.value;
                  const next = value === "all" ? "all" : Number(value);
                  setSelectedMarketId(next);
                  loadRemoteSkills(next === "all" ? undefined : Number(next));
                }}
              >
                <option value="all">{t("allMarkets")}</option>
                {markets.map((market) => (
                  <option key={market.id} value={market.id}>{market.owner}/{market.name}</option>
                ))}
              </select>
              <button className="btn btn-secondary" onClick={() => loadRemoteSkills(selectedMarketId === "all" ? undefined : Number(selectedMarketId))} disabled={skillLoading}>
                {t("refresh")}
              </button>
              <button className="btn btn-secondary" onClick={() => checkRemoteUpdates(selectedMarketId === "all" ? undefined : Number(selectedMarketId))} disabled={skillLoading}>
                {t("checkRemoteUpdates")}
              </button>
              <button className="btn btn-secondary" onClick={() => checkRemoteUpdates(undefined)} disabled={skillLoading}>
                {t("scanAllRemote")}
              </button>
            </div>
            {updates.length === 0 ? (
              <div className="empty-state">{t("remoteNoUpdate")}</div>
            ) : (
              <div className="skill-list">
                <table className="skill-table">
                  <thead>
                    <tr>
                      <th>market</th>
                      <th>{t("skills")}</th>
                      <th>{t("remoteUrl")}</th>
                      <th>old</th>
                      <th>new</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    {Array.from(groupedUpdates.entries()).map(([marketId, group]) => (
                      <>
                        {group.map((update) => (
                          <tr key={update.id}>
                            <td>{marketTitles[marketId] ?? marketId}</td>
                            <td>{update.skill_name}</td>
                            <td>{update.remote_url}</td>
                            <td>{update.old_hash.slice(0, 12)}</td>
                            <td>{update.new_hash.slice(0, 12)}</td>
                            <td>
                              <button className="btn btn-small btn-secondary" onClick={() => viewRemoteDiff(update)} disabled={diffLoading}>
                                {t("checkUpdates")}
                              </button>
                              <button className="btn btn-small btn-secondary" onClick={() => downloadRemoteSkill(remoteSkills.find((s) => s.id === update.id) || filteredRemoteSkills[0])} disabled={skillLoading}>
                                {t("downloadToSsot")}
                              </button>
                            </td>
                          </tr>
                        ))}
                      </>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}

      {selectedDiff && ('''

start = lines.index(old_skills_block.splitlines()[0])
end = start + len(old_skills_block.splitlines())
replacement = '''      {activeTab === "skills" && (
        <>
          <div className="action-bar">
            <select
              className="sort-select"
              value={filterScope}
              onChange={(e) => {
                const value = e.target.value;
                setFilterScope(value);
                if (value === "all") {
                  loadRemoteInstallations(undefined, selectedMarketId === "all" ? undefined : Number(selectedMarketId));
                } else if (value.startsWith("project:")) {
                  const pid = Number(value.split(":")[1]);
                  loadRemoteInstallations(pid, selectedMarketId === "all" ? undefined : Number(selectedMarketId));
                } else {
                  loadRemoteInstallations(0, selectedMarketId === "all" ? undefined : Number(selectedMarketId));
                }
              }}
            >
              <option value="all">{t("remoteScopeGlobal")} / {t("allMarkets")}</option>
              <option value="global">{t("remoteScopeGlobal")}</option>
              {projects.map((project) => (
                <option key={project.id} value={`project:${project.id}`}>{project.name}</option>
              ))}
            </select>
            <select
              className="sort-select"
              value={selectedMarketId}
              onChange={(e) => {
                const value = e.target.value;
                const next = value === "all" ? "all" : Number(value);
                setSelectedMarketId(next);
                loadRemoteSkills(next === "all" ? undefined : Number(next));
                loadRemoteInstallations(filterScope === "all" ? undefined : filterScope.startsWith("project:") ? Number(filterScope.split(":")[1]) : 0, next === "all" ? undefined : Number(next));
              }}
            >
              <option value="all">{t("allMarkets")}</option>
              {markets.map((market) => (
                <option key={market.id} value={market.id}>{market.owner}/{market.name}</option>
              ))}
            </select>
            <button className="btn btn-secondary" onClick={() => loadRemoteSkills(selectedMarketId === "all" ? undefined : Number(selectedMarketId))} disabled={skillLoading}>
              {t("refresh")}
            </button>
            <button className="btn btn-secondary" onClick={handleSyncAllRemoteInstallations} disabled={remoteLoading || skillLoading}>
              {t("remoteSyncAll")}
            </button>
          </div>

          <div className="section">
            <h3 className="section-title">{t("remoteManagement")}</h3>
            {remoteInstallationError ? (
              <div className="empty-state">{remoteInstallationError}</div>
            ) : filteredRemoteInstallations.length === 0 ? (
              <div className="empty-state">{t("noMatch")}</div>
            ) : (
              <div className="skill-list">
                <table className="skill-table">
                  <thead>
                    <tr>
                      <th>{t("skills")}</th>
                      <th>{t("remoteUrl")}</th>
                      <th>{t("market")}</th>
                      <th>{t("remoteScope")}</th>
                      <th>{t("remoteInstalled")}</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredRemoteInstallations.map((inst) => (
                      <tr key={`${inst.id}-${inst.scope}`}>
                        <td>{inst.skillName}</td>
                        <td>{inst.remoteUrl}</td>
                        <td>{inst.marketTitle}</td>
                        <td>{inst.scope === "global" ? t("remoteScopeGlobal") : t("remoteScopeProject")}</td>
                        <td>{inst.installedAt ? t("remoteInstalledHere") : t("remoteNotInstalledHere")}</td>
                        <td>
                          <button className="btn btn-small btn-secondary" onClick={() => handleToggleRemoteInstallation(inst, inst.scope === "global")} disabled={remoteLoading}>
                            {inst.scope === "global" ? t("remoteUninstall") : t("remoteInstall")}
                          </button>
                          <button className="btn btn-small btn-secondary" onClick={() => handleSyncRemoteInstallation(inst)} disabled={remoteLoading}>
                            {t("syncRemoteSkillToTools")}
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <div className="section">
            <h3 className="section-title">{t("checkRemoteUpdates")}</h3>
            <div className="action-bar">
              <select
                className="sort-select"
                value={selectedMarketId}
                onChange={(e) => {
                  const value = e.target.value;
                  const next = value === "all" ? "all" : Number(value);
                  setSelectedMarketId(next);
                  loadRemoteSkills(next === "all" ? undefined : Number(next));
                }}
              >
                <option value="all">{t("allMarkets")}</option>
                {markets.map((market) => (
                  <option key={market.id} value={market.id}>{market.owner}/{market.name}</option>
                ))}
              </select>
              <button className="btn btn-secondary" onClick={() => loadRemoteSkills(selectedMarketId === "all" ? undefined : Number(selectedMarketId))} disabled={skillLoading}>
                {t("refresh")}
              </button>
              <button className="btn btn-secondary" onClick={() => checkRemoteUpdates(selectedMarketId === "all" ? undefined : Number(selectedMarketId))} disabled={skillLoading}>
                {t("checkRemoteUpdates")}
              </button>
              <button className="btn btn-secondary" onClick={() => checkRemoteUpdates(undefined)} disabled={skillLoading}>
                {t("scanAllRemote")}
              </button>
            </div>
            {updates.length === 0 ? (
              <div className="empty-state">{t("remoteNoUpdate")}</div>
            ) : (
              <div className="skill-list">
                <table className="skill-table">
                  <thead>
                    <tr>
                      <th>market</th>
                      <th>{t("skills")}</th>
                      <th>{t("remoteUrl")}</th>
                      <th>old</th>
                      <th>new</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    {Array.from(groupedUpdates.entries()).map(([marketId, group]) => (
                      <>
                        {group.map((update) => (
                          <tr key={update.id}>
                            <td>{marketTitles[marketId] ?? marketId}</td>
                            <td>{update.skill_name}</td>
                            <td>{update.remote_url}</td>
                            <td>{update.old_hash.slice(0, 12)}</td>
                            <td>{update.new_hash.slice(0, 12)}</td>
                            <td>
                              <button className="btn btn-small btn-secondary" onClick={() => viewRemoteDiff(update)} disabled={diffLoading}>
                                {t("checkUpdates")}
                              </button>
                              <button className="btn btn-small btn-secondary" onClick={() => downloadRemoteSkill(remoteSkills.find((s) => s.id === update.id) || filteredRemoteSkills[0])} disabled={skillLoading}>
                                {t("downloadToSsot")}
                              </button>
                            </td>
                          </tr>
                        ))}
                      </>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}

      {selectedDiff && ('''

assert lines[start] == old_skills_block.splitlines()[0]
assert lines[end-1] == old_skills_block.splitlines()[-1]
lines[start:end] = replacement.splitlines()

path.write_text('\n'.join(lines), encoding='utf-8', newline='')
