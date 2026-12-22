// Copyright (c) 2026 Skill Manager Contributors
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import MarketSourcesModal from "./MarketSourcesModal";
import type { Market } from "../types";

vi.mock("./Icon", () => ({ Icon: () => null }));

const makeT = (key: string) => key;

const builtinMarket: Market = {
  id: 1,
  provider: "github",
  owner: "anthropics",
  name: "skills",
  branch: "main",
  enabled: true,
  last_indexed_at: null,
  last_checked_at: null,
  last_commit_sha: null,
  layout: "subdir",
  created_at: "",
  updated_at: "",
};

const userMarket: Market = {
  id: 2,
  provider: "github",
  owner: "alice",
  name: "my-market",
  branch: "main",
  enabled: true,
  last_indexed_at: null,
  last_checked_at: null,
  last_commit_sha: null,
  layout: "subdir",
  created_at: "",
  updated_at: "",
};

describe("MarketSourcesModal", () => {
  it("does not render Delete button for builtin market (issue #27 AC5)", () => {
    render(
      <MarketSourcesModal
        t={makeT}
        markets={[builtinMarket]}
        loading={false}
        skillCounts={[]}
        marketErrors={{}}
        onAddToggle={vi.fn()}
        showAdd={false}
        marketUrl=""
        setMarketUrl={vi.fn()}
        marketBranch=""
        setMarketBranch={vi.fn()}
        marketLayout="auto"
        setMarketLayout={vi.fn()}
        onAddByUrl={vi.fn()}
        onToggle={vi.fn()}
        onDeleteRequest={vi.fn()}
        onSyncIndex={vi.fn()}
        onChangeLayout={vi.fn()}
        onClose={vi.fn()}
      />
    );

    // Builtin market shows friendly name
    expect(screen.getByText("Anthropic Skills")).toBeInTheDocument();
    // Builtin market does NOT show Delete button
    expect(screen.queryByRole("button", { name: "deleteMarket" })).not.toBeInTheDocument();
  });

  it("renders Delete button for user market", () => {
    render(
      <MarketSourcesModal
        t={makeT}
        markets={[userMarket]}
        loading={false}
        skillCounts={[]}
        marketErrors={{}}
        onAddToggle={vi.fn()}
        showAdd={false}
        marketUrl=""
        setMarketUrl={vi.fn()}
        marketBranch=""
        setMarketBranch={vi.fn()}
        marketLayout="auto"
        setMarketLayout={vi.fn()}
        onAddByUrl={vi.fn()}
        onToggle={vi.fn()}
        onDeleteRequest={vi.fn()}
        onSyncIndex={vi.fn()}
        onChangeLayout={vi.fn()}
        onClose={vi.fn()}
      />
    );

    // User market shows owner/name format
    expect(screen.getByText("alice/my-market")).toBeInTheDocument();
    // User market DOES show Delete button
    expect(screen.getByRole("button", { name: "deleteMarket" })).toBeInTheDocument();
  });

  it("shows builtin badge for builtin market (issue #36 AC4)", () => {
    render(
      <MarketSourcesModal
        t={makeT}
        markets={[builtinMarket]}
        loading={false}
        skillCounts={[]}
        marketErrors={{}}
        onAddToggle={vi.fn()}
        showAdd={false}
        marketUrl=""
        setMarketUrl={vi.fn()}
        marketBranch=""
        setMarketBranch={vi.fn()}
        marketLayout="auto"
        setMarketLayout={vi.fn()}
        onAddByUrl={vi.fn()}
        onToggle={vi.fn()}
        onDeleteRequest={vi.fn()}
        onSyncIndex={vi.fn()}
        onChangeLayout={vi.fn()}
        onClose={vi.fn()}
      />
    );

    expect(screen.getByText("builtinBadge")).toBeInTheDocument();
  });
});
