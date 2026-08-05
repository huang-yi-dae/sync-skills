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

# SkillListRow -> separate remote row variant, keep original for local skills.
old = Path('src/components/SkillListRow.tsx').read_text(encoding='utf-8')
new = '''// Copyright (c) 2026 Skill Manager Contributors
// SPDX-License-Identifier: AGPL-3.0-only

import type { SkillView, Tool, InstallationInfo } from "../types";
import type { TranslateFn } from "../i18n";
import * as api from "../api";

interface SkillListRowProps {
  skill: SkillView;
  tools: Tool[];
  t: TranslateFn;
  hasUpdate: boolean;
  syncing: boolean;
  checkingSingle: boolean;
  getInstallStatus: (skill: SkillView, toolId: number) => InstallationInfo | undefined;
  onToggle: (skillId: number, toolId: number, active: boolean) => void;
  onSync: () => void;
  onCheckUpdate: () => void;
  onHealthCheck: () => void;
  onEdit: () => void;
}

interface RemoteSkillListRowProps {
  remoteSkill: api.RemoteInstallation;
  t: TranslateFn;
  syncing: boolean;
  onSync: () => void;
  onToggle: (scope: string, active: boolean) => void;
}

export function SkillListRow({
  skill, tools, t, hasUpdate, syncing, checkingSingle,
  getInstallStatus, onToggle, onSync, onCheckUpdate, onHealthCheck, onEdit,
}: SkillListRowProps) {
  return (
    <>
      <tr className={\`skill-list-main \${hasUpdate ? "skill-has-update" : ""}\`}>
        <td className="col-name">
          <span className="list-skill-name">{skill.name}</span>
          {hasUpdate && <span className="update-indicator" title={t("updateAvailable")}>●</span>}
          {syncing && <span className="sync-spinner">⟳</span>}
          {skill.description && <span className="list-skill-desc">{skill.description}</span>}
        </td>
        {tools.map((tool) => {
          const inst = getInstallStatus(skill, tool.id);
          const isActive = inst?.status === "active";
          return (
            <td key={tool.id} className="col-tool">
              <label className="toggle-label list-toggle">
                <input
                  type="checkbox"
                  checked={isActive}
                  onChange={(e) => onToggle(skill.id, tool.id, e.target.checked)}
                />
                {inst?.synced_at && <span className="sync-dot" title={inst.synced_at} />}
              </label>
            </td>
          );
        })}
        <td className="col-actions">
          <button className="btn btn-small" onClick={onEdit} title={t("editSkill")}>
            {t("editSkill")}
          </button>
        </td>
      </tr>
      <tr className="skill-list-actions">
        <td colSpan={tools.length + 2}>
          <div className="list-action-row">
            <button
              className="btn btn-small btn-primary"
              onClick={onSync}
              disabled={syncing}
            >
              {syncing ? t("syncingCard") : t("syncNow")}
            </button>
            <button
              className="btn btn-small"
              onClick={onCheckUpdate}
              disabled={checkingSingle}
            >
              {checkingSingle ? t("checkingUpdate") : t("checkUpdate")}
            </button>
            <button className="btn btn-small" onClick={onHealthCheck}>
              {t("healthCheck")}
            </button>
          </div>
        </td>
      </tr>
    </>
  );
}

export function RemoteSkillListRow({ remoteSkill, t, syncing, onSync, onToggle }: RemoteSkillListRowProps) {
  return (
    <>
      <tr className="skill-list-main">
        <td className="col-name">
          <span className="list-skill-name">{remoteSkill.skillName}</span>
          <span className="badge badge-update" style={{ marginLeft: 8 }}>Remote</span>
        </td>
        <td className="col-tool" colSpan={Math.max(1, 1)}>
          <span style={{ fontSize: 12, color: "var(--text-muted)" }}>{remoteSkill.marketTitle}</span>
        </td>
        <td className="col-actions">
          <button className="btn btn-small" onClick={() => onToggle("global", !remoteSkill.scope === "global")} disabled={syncing}>
            {remoteSkill.scope === "global" ? t("remoteUninstall") : t("remoteInstall")}
          </button>
        </td>
      </tr>
      <tr className="skill-list-actions">
        <td colSpan={3}>
          <div className="list-action-row">
            <button className="btn btn-small btn-primary" onClick={onSync} disabled={syncing}>
              {syncing ? t("syncingCard") : t("syncNow")}
            </button>
          </div>
        </td>
      </tr>
    </>
  );
}
'''
Path('src/components/SkillListRow.tsx').write_text(new, encoding='utf-8', newline='')
