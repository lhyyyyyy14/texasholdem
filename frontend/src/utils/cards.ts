import type { CardCode } from "../protocol/types";

export type Suit = "s" | "h" | "d" | "c";

const SUIT_SYMBOL: Record<Suit, string> = {
  s: "♠",
  h: "♥",
  d: "♦",
  c: "♣",
};

const RED_SUITS = new Set(["h", "d"]);

export interface ParsedCard {
  rank: string; // 显示用，"10" 而不是 "T"
  suit: Suit;
  symbol: string;
  isRed: boolean;
}

export function parseCard(code: CardCode): ParsedCard | null {
  if (!code || code.length !== 2) return null;
  const [rankChar, suitChar] = code;
  const suit = suitChar as Suit;
  if (!(suit in SUIT_SYMBOL)) return null;
  return {
    rank: rankChar === "T" ? "10" : rankChar,
    suit,
    symbol: SUIT_SYMBOL[suit],
    isRed: RED_SUITS.has(suit),
  };
}

/** 是否为“不可见但存在”的牌背标记（"??"）。 */
export function isHiddenCard(code: CardCode): boolean {
  return code === "??";
}
