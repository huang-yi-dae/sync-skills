// Copyright (c) 2026 Skill Manager Contributors
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, it, expect, vi } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import MarketSourcesModal from "./MarketSourcesModal";
import type { Market, RemoteSkill } from "../types";
// The layout contract lives in App.css; read it as text so the assertions
// below fail if a future edit drops the scroll / viewport rules. jsdom has no
// layout engine, so actual geometry is verified in a real browser (see the
// Playwright notes in the PR / docs).
// @ts-expect-error vitest runs on Node, but the app tsconfig ships no Node types.
import { readFileSync } from "node:fs";

// The test command runs from the repo root (see package.json), so this
// relative path resolves to src/App.css in CI and locally.
const appCss: string = readFileSync("src/App.css", "utf8");

const t = (key: string) => key;

function market(id: number, overrides: Partial<Market> = {}): Market {
  return {
    id,
    provider: "github",
    owner: `owner${id}`,
    name: `market${id}`,
    branch: "main",
    enabled: true,
    last_indexed_at: null,
    last_checked_at: null,
    last_commit_sha: null,
    created_at: "2026-01-01 00:00:00",
    updated_at: "2026-01-01 00:00:00",
    layout: "subdir",
    ...overrides,
  };
}

function renderModal(overrides: Partial<React.ComponentProps<typeof MarketSourcesModal>> = {}) {
  const props: React.ComponentProps<typeof MarketSourcesModal> = {
    t,
    markets: [market(1), market(2, { enabled: false }), market(3)],
    loading: false,
    skillCounts: [] as RemoteSkill[],
    marketErrors: {},
    onAddToggle: vi.fn(),
    showAdd: false,
    marketUrl: "",
    setMarketUrl: vi.fn(),
    marketBranch: "",
    setMarketBranch: vi.fn(),
    marketLayout: "auto",
    setMarketLayout: vi.fn(),
    onAddByUrl: vi.fn(),
    onToggle: vi.fn(),
    onDeleteRequest: vi.fn(),
    onSyncIndex: vi.fn(),
    onChangeLayout: vi.fn(),
    builtinIds: new Set(["1"]),
    builtinLabels: { "1": "Builtin Market" },
    onClose: vi.fn(),
    ...overrides,
  };
  const view = render(<MarketSourcesModal {...props} />);
  const dialog = screen.getByRole("dialog");
  const list = screen.getByRole("region", { name: "marketSourcesList" });
  const header = dialog.querySelector(".market-sources-header") as HTMLElement;
  const form = dialog.querySelector(".market-sources-form") as HTMLElement;
  return { view, props, dialog, list, header, form };
}

/** Body of the first `selector { ... }` block in App.css. */
function cssRuleBody(selector: string): string {
  const start = appCss.indexOf(`${selector} {`);
  expect(start, `missing CSS rule for ${selector}`).toBeGreaterThanOrEqual(0);
  const open = appCss.indexOf("{", start);
  const close = appCss.indexOf("}", open);
  return appCss.slice(open + 1, close).replace(/\s+/g, " ");
}

describe("MarketSourcesModal — scroll layout (issue #37)", () => {
  it("keeps the title, close button and add-source form outside the scroll list", () => {
    const { dialog, list, header, form } = renderModal();

    // Header and form are siblings of the list, never descendants.
    expect(list.contains(header)).toBe(false);
    expect(list.contains(form)).toBe(false);
    expect(header.parentElement).toBe(dialog);
    expect(form.parentElement).toBe(dialog);

    expect(within(header).getByRole("heading", { name: "marketSourcesTitle" })).toBeInTheDocument();
    expect(within(header).getByRole("button", { name: "close" })).toBeInTheDocument();
    expect(within(form).getByPlaceholderText("addMarketUrlPlaceholder")).toBeInTheDocument();

    expect(within(list).queryByRole("heading")).toBeNull();
    expect(within(list).queryByRole("button", { name: "close" })).toBeNull();
    expect(within(list).queryByPlaceholderText("addMarketUrlPlaceholder")).toBeNull();
  });

  it("exposes exactly one labelled, keyboard-reachable scroll container", () => {
    const { dialog, list } = renderModal();

    expect(dialog.querySelectorAll(".market-sources-list")).toHaveLength(1);
    expect(list).toHaveAttribute("tabindex", "0");
    expect(list).toHaveAccessibleName("marketSourcesList");
    expect(list.className).toContain("market-sources-list");
  });

  it("renders every source inside the list, including the last one and its actions", () => {
    const { list } = renderModal({ markets: [market(1), market(2), market(3)] });

    const rows = Array.from(list.querySelectorAll<HTMLElement>(".source-row"));
    expect(rows).toHaveLength(3);
    rows.forEach((row, index) => {
      expect(list.contains(row)).toBe(true);
      expect(row).toHaveAttribute("data-market-id", String(index + 1));
      expect(row.querySelector(".source-info")).not.toBeNull();
      expect(row.querySelector(".source-actions")).not.toBeNull();
    });

    // The last source exposes all of its controls (layout / sync / enable / delete).
    const lastRow = rows[rows.length - 1];
    expect(within(lastRow).getByRole("button", { name: "syncMarketIndex" })).toBeInTheDocument();
    expect(within(lastRow).getByRole("button", { name: "disable" })).toBeInTheDocument();
    expect(within(lastRow).getByRole("button", { name: "deleteMarket" })).toBeInTheDocument();
    expect(within(lastRow).getAllByRole("combobox").length).toBeGreaterThan(0);
  });

  it("keeps the expanded add-source hint outside the scroll list", async () => {
    const { list, form } = renderModal({ showAdd: true });

    expect(within(form).getByText("addMarketUrlHint")).toBeInTheDocument();
    expect(within(list).queryByText("addMarketUrlHint")).toBeNull();
  });

  it("renders the empty state inside the scroll list", () => {
    const { list } = renderModal({ markets: [] });

    expect(within(list).getByText("marketEmpty")).toBeInTheDocument();
  });

  it("still closes from the header button and the backdrop", async () => {
    const user = userEvent.setup();
    const { props, dialog } = renderModal();

    await user.click(within(dialog).getByRole("button", { name: "close" }));
    expect(props.onClose).toHaveBeenCalledTimes(1);

    await user.click(dialog.parentElement as HTMLElement);
    expect(props.onClose).toHaveBeenCalledTimes(2);
  });
});

/** Text of one whole `@media (...) { ... }` block (brace balanced). */
function mediaBlock(query: string): string {
  const start = appCss.indexOf(query);
  expect(start, `missing media query ${query}`).toBeGreaterThanOrEqual(0);
  let depth = 0;
  for (let i = appCss.indexOf("{", start); i < appCss.length; i += 1) {
    if (appCss[i] === "{") depth += 1;
    else if (appCss[i] === "}") {
      depth -= 1;
      if (depth === 0) return appCss.slice(start, i + 1).replace(/\s+/g, " ");
    }
  }
  throw new Error(`unbalanced media query ${query}`);
}

/** CSS text with every `@media (...) { ... }` block removed. */
function stripMediaBlocks(css: string): string {
  let out = css;
  for (;;) {
    const start = out.indexOf("@media");
    if (start < 0) return out;
    let depth = 0;
    let end = -1;
    for (let i = out.indexOf("{", start); i < out.length; i += 1) {
      if (out[i] === "{") depth += 1;
      else if (out[i] === "}") {
        depth -= 1;
        if (depth === 0) {
          end = i + 1;
          break;
        }
      }
    }
    if (end < 0) return out;
    out = out.slice(0, start) + out.slice(end);
  }
}

describe("MarketSourcesModal — CSS layout contract (issue #37)", () => {
  it("bounds the dialog by the viewport and drops the fixed min-width", () => {
    const body = cssRuleBody(".market-sources-modal");

    expect(body).toContain("max-height: calc(100dvh - 32px)");
    expect(body).toContain("min-width: 0");
    expect(body).toContain("flex-direction: column");
    expect(body).toContain("overflow: hidden");
    // Width follows the viewport so narrow windows adapt instead of clipping.
    expect(body).toContain("width: min(640px, calc(100vw - 32px))".replace(/ /g, " "));
  });

  it("makes the source list the only vertical scroll area", () => {
    const body = cssRuleBody(".market-sources-modal .market-sources-list");

    expect(body).toContain("overflow-y: auto");
    expect(body).toContain("min-height: 0");
    expect(body).toContain("flex: 1 1 auto");
  });

  it("keeps header and form out of the flex growth so they never scroll away", () => {
    for (const selector of [".market-sources-modal .market-sources-header", ".market-sources-modal .market-sources-form"]) {
      expect(cssRuleBody(selector)).toContain("flex: 0 0 auto");
    }
  });

  it("keeps the single-line row layout at full width and stacks only when narrow", () => {
    // Regression guard: an unconditional flex-wrap (plus a 240px info basis and
    // content-sized actions) made every row stack even on a full-size desktop.
    expect(stripMediaBlocks(appCss)).not.toMatch(/\.market-sources-modal \.source-row \{[^}]*flex-wrap/);
    const narrow = mediaBlock("@media (max-width: 640px)");
    expect(narrow).toContain(".market-sources-modal .source-row { flex-wrap: wrap; }");
  });

  it("reserves a focus-ring gutter inside the scroll list", () => {
    // Global focus rings are 2px outline + 2px offset; without padding the
    // scroll box clips them on the left / top / bottom edges.
    const body = cssRuleBody(".market-sources-modal .market-sources-list");
    expect(body).toContain("padding: 4px 6px 4px 4px");
  });

  it("lets an unbroken source name shrink and break instead of overflowing", () => {
    expect(cssRuleBody(".market-sources-modal .source-info")).toContain("min-width: 0");
    expect(cssRuleBody(".market-sources-modal .source-name")).toContain("min-width: 0");
    const nameSpan = cssRuleBody(".market-sources-modal .source-name > span");
    expect(nameSpan).toContain("min-width: 0");
    expect(nameSpan).toContain("overflow-wrap: anywhere");
  });

  it("falls back to scrolling the whole dialog when the pinned chrome cannot fit", () => {
    const short = mediaBlock("@media (max-height: 220px)");
    expect(short).toContain(".market-sources-modal { overflow-y: auto; }");
    expect(short).toContain("flex: 0 0 auto");
    expect(short).toContain("overflow-y: visible");
  });

  it("adapts chrome at narrow widths and low heights", () => {
    expect(mediaBlock("@media (max-width: 640px)")).toContain(".market-sources-modal { padding: 18px; }");
    expect(mediaBlock("@media (max-height: 520px)")).toContain(".market-sources-modal { padding: 16px; }");
  });
});
