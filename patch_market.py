from pathlib import Path

text = Path('src/components/SkillMarketPanel.tsx').read_text(encoding='utf-8')
start = text.index('      {activeTab === "skills" && (')
end = text.index('      {selectedDiff && (')
skills_block = text[start:end]

skills_new = '''      {activeTab === "skills" && (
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
Path('src/components/SkillMarketPanel.tsx').write_text(text[:start] + skills_new + text[end:], encoding='utf-8', newline='')
