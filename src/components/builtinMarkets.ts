// Copyright (c) 2026 Skill Manager Contributors
// SPDX-License-Identifier: AGPL-3.0-only

// Shared builtin market identity for the frontend.
// Identity is the stable natural key `${owner}/${name}` — NOT the numeric
// database id (which differs per install and is not stable across migrations).
// This single definition is used by SkillMarketPanel and MarketSourcesModal so
// the three call sites cannot drift apart (issues #27 AC5, #36 AC4).
import type { Market } from "../types";

export const BUILTIN_MARKET_NATURAL_KEYS = new Set<string>([
  "anthropics/skills",
  "obra/superpowers",
  "mattpocock/skills",
]);

export const BUILTIN_MARKET_LABELS: Record<string, string> = {
  "anthropics/skills": "Anthropic Skills",
  "obra/superpowers": "Superpowers Skills",
  "mattpocock/skills": "Matt Pocock Skills",
};

export function isBuiltinMarket(market: Pick<Market, "owner" | "name">): boolean {
  return BUILTIN_MARKET_NATURAL_KEYS.has(market.owner + "/" + market.name);
}

export function marketTitleFor(market: Pick<Market, "owner" | "name">): string {
  const key = market.owner + "/" + market.name;
  return BUILTIN_MARKET_LABELS[key] ?? key;
}