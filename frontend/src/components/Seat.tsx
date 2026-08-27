import type { Seat as SeatData, MatchStatus } from "../protocol/types";
import type { SeatPosition } from "../utils/seatLayout";
import { AI_META } from "../utils/ai";
import { Card } from "./Card";
import { useDeadline } from "../hooks/useDeadline";
import "./Seat.css";

interface SeatProps {
  seat: SeatData;
  position: SeatPosition;
  isLocalSeat: boolean;
  matchStatus: MatchStatus;
  deadlineAt: string | null;
  totalTimeoutSec: number;
  getServerNow: () => number;
  onOpenEmpty: (seat: number) => void;
  onOpenOccupiedMenu: (seat: number) => void;
}

export function Seat({
  seat,
  position,
  isLocalSeat,
  matchStatus,
  deadlineAt,
  totalTimeoutSec,
  getServerNow,
  onOpenEmpty,
  onOpenOccupiedMenu,
}: SeatProps) {
  const { secondsLeft, expired } = useDeadline(seat.is_acting ? deadlineAt : null, getServerNow);

  const style = {
    left: `${position.leftPct}%`,
    top: `${position.topPct}%`,
  };

  if (!seat.occupied) {
    const canAdd = matchStatus === "SETUP";
    return (
      <div className="seat seat--empty" style={style}>
        {canAdd ? (
          <button
            className="seat__add-btn"
            onClick={() => onOpenEmpty(seat.seat)}
            aria-label={`在座位 ${seat.seat} 添加 AI`}
          >
            +
          </button>
        ) : (
          <div className="seat__empty-marker" aria-hidden />
        )}
      </div>
    );
  }

  const meta = seat.ai_type ? AI_META[seat.ai_type] : null;
  const suitSymbol = meta ? meta.suitSymbol : "♟";
  const badgeCode = meta ? meta.codeShort : "";
  const clickableMenu = matchStatus === "SETUP" && !isLocalSeat;

  const ringFraction =
    seat.is_acting && totalTimeoutSec > 0 && secondsLeft !== null
      ? Math.max(0, Math.min(1, secondsLeft / totalTimeoutSec))
      : null;

  return (
    <div
      className={[
        "seat",
        seat.status === "FOLDED" ? "seat--folded" : "",
        seat.status === "ELIMINATED" ? "seat--eliminated" : "",
        seat.is_acting ? "seat--acting" : "",
        isLocalSeat ? "seat--local" : "",
      ]
        .filter(Boolean)
        .join(" ")}
      style={style}
    >
      <button
        className="seat__card bordered-panel"
        onClick={clickableMenu ? () => onOpenOccupiedMenu(seat.seat) : undefined}
        disabled={!clickableMenu}
        style={
          ringFraction !== null
            ? {
                boxShadow: `inset 0 0 0 3px ${expired ? "var(--color-seal-red)" : "var(--color-dust-gold)"}`,
              }
            : undefined
        }
      >
        <div className="seat__badge-row">
          <span className="seat__badge-symbol">{suitSymbol}</span>
          {seat.is_button && <span className="seat__flag seat__flag--button">D</span>}
          {seat.is_small_blind && <span className="seat__flag seat__flag--sb">SB</span>}
          {seat.is_big_blind && <span className="seat__flag seat__flag--bb">BB</span>}
        </div>

        <div className="seat__name">
          {seat.display_name}
          {badgeCode && !isLocalSeat ? ` ${badgeCode}` : ""}
        </div>

        <div className="seat__stack font-numeric">{seat.stack.toLocaleString("en-US")}</div>

        {seat.street_committed > 0 && (
          <div className="seat__committed font-numeric">投入 {seat.street_committed}</div>
        )}

        <div className="seat__cards">
          <Card code={seat.hole_cards?.[0] ?? null} size="sm" />
          <Card code={seat.hole_cards?.[1] ?? null} size="sm" />
        </div>

        {seat.status === "ALL_IN" && <div className="seat__stamp seat__stamp--allin">ALL IN</div>}
        {seat.status === "ELIMINATED" && <div className="seat__stamp seat__stamp--out">OUT</div>}
        {seat.last_action?.reason && (
          <div className="seat__timeout-badge">
            {seat.last_action.reason === "TIMEOUT" ? "超时" : "系统兜底"}
          </div>
        )}
        {seat.is_acting && (
          <div className="seat__countdown font-numeric">
            {totalTimeoutSec === 0 ? "行动中" : expired ? "已超时" : secondsLeft}
          </div>
        )}
      </button>
    </div>
  );
}
