import { parseCard, isHiddenCard } from "../utils/cards";
import type { CardCode } from "../protocol/types";
import "./Card.css";

interface CardProps {
  code: CardCode | null;
  size?: "sm" | "md" | "lg";
  faded?: boolean;
  dealDelayMs?: number;
}

/** 单张扑克牌：明牌 / 牌背 / 空位三态，尺寸比例 58:82（前端风格.md §4.1）。 */
export function Card({ code, size = "md", faded = false, dealDelayMs }: CardProps) {
  const style = dealDelayMs !== undefined ? { animationDelay: `${dealDelayMs}ms` } : undefined;

  if (!code) {
    return <div className={`pk-card pk-card--${size} pk-card--placeholder`} aria-hidden />;
  }

  if (isHiddenCard(code)) {
    return (
      <div
        className={`pk-card pk-card--${size} pk-card--back`}
        style={style}
        role="img"
        aria-label="牌背"
      />
    );
  }

  const parsed = parseCard(code);
  if (!parsed) {
    return <div className={`pk-card pk-card--${size} pk-card--placeholder`} aria-hidden />;
  }

  return (
    <div
      className={`pk-card pk-card--${size} pk-card--face ${parsed.isRed ? "pk-card--red" : "pk-card--black"} ${
        faded ? "pk-card--faded" : ""
      }`}
      style={style}
      role="img"
      aria-label={`${parsed.rank}${parsed.symbol}`}
    >
      <span className="pk-card__corner pk-card__corner--tl">
        <span className="pk-card__rank">{parsed.rank}</span>
        <span className="pk-card__suit">{parsed.symbol}</span>
      </span>
      <span className="pk-card__suit pk-card__suit--center">{parsed.symbol}</span>
      <span className="pk-card__corner pk-card__corner--br">
        <span className="pk-card__rank">{parsed.rank}</span>
        <span className="pk-card__suit">{parsed.symbol}</span>
      </span>
    </div>
  );
}
