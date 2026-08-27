import type { HandResultPayload, MatchOverPayload, Seat as SeatData } from "../protocol/types";
import { Card } from "./Card";
import { useDeadline } from "../hooks/useDeadline";
import "./SettlementOverlay.css";

interface SettlementOverlayProps {
  handResult: HandResultPayload;
  matchOver: MatchOverPayload | null;
  seats: SeatData[];
  localSeat: number;
  matchStatus: "RUNNING" | "PAUSED";
  getServerNow: () => number;
  onNextHand: () => void;
  onPause: () => void;
  onResume: () => void;
  onLeave: () => void;
}

const POT_KIND_LABEL: Record<string, string> = {
  WIN: "赢得",
  SPLIT: "平分",
  ODD_CHIP: "零头筹码",
};

function seatName(seats: SeatData[], seat: number): string {
  return seats.find((s) => s.seat === seat)?.display_name ?? `座位 ${seat}`;
}

function potLabel(index: number): string {
  if (index === 0) return "主池";
  return `边池 ${index}`;
}

export function SettlementOverlay({
  handResult,
  matchOver,
  seats,
  localSeat,
  matchStatus,
  getServerNow,
  onNextHand,
  onPause,
  onResume,
  onLeave,
}: SettlementOverlayProps) {
  const { secondsLeft } = useDeadline(matchOver ? null : handResult.next_hand_at, getServerNow);
  const localNet = handResult.net_change[String(localSeat)] ?? 0;

  return (
    <div className="modal-backdrop settlement-backdrop">
      <div className="settlement-card bordered-panel">
        {!matchOver && handResult.next_hand_at && (
          <div className="settlement-card__countdown font-numeric">
            {matchStatus === "PAUSED" ? "已暂停" : secondsLeft}
          </div>
        )}

        <h2 className="settlement-card__title font-display">
          {handResult.went_to_showdown ? "摊牌" : "收池"}
        </h2>

        {handResult.went_to_showdown && handResult.reveals.length > 0 && (
          <div className="settlement-card__reveals">
            {handResult.reveals.map((r) => (
              <div key={r.seat} className="reveal-row">
                <div className="reveal-row__name">{seatName(seats, r.seat)}</div>
                <div className="reveal-row__cards">
                  {r.hole_cards.map((c, i) => (
                    <Card key={i} code={c} size="sm" faded={!r.best_five.includes(c)} />
                  ))}
                </div>
                <div className="reveal-row__hand-name">{r.hand_name}</div>
              </div>
            ))}
          </div>
        )}

        <div className="settlement-card__pots">
          {handResult.pots.map((pot) => (
            <div key={pot.index} className="pot-row">
              <div className="pot-row__label">{potLabel(pot.index)}</div>
              <div className="pot-row__winners">
                {pot.winners.map((w, i) => (
                  <div className="pot-row__winner" key={i}>
                    <span className="pot-row__seal">{w.kind === "SPLIT" ? "分" : "胜"}</span>
                    {seatName(seats, w.seat)} {POT_KIND_LABEL[w.kind] ?? w.kind}{" "}
                    <span className="font-numeric">{w.amount}</span>
                  </div>
                ))}
              </div>
            </div>
          ))}

          {handResult.refunds.map((r) => (
            <div key={`refund-${r.seat}`} className="pot-row pot-row--refund">
              <div className="pot-row__label">退还</div>
              <div className="pot-row__winners">
                ↩ {seatName(seats, r.seat)} <span className="font-numeric">{r.amount}</span>
              </div>
            </div>
          ))}
        </div>

        <div className={`settlement-card__net font-numeric ${localNet >= 0 ? "net--positive" : "net--negative"}`}>
          {localNet >= 0 ? "+" : "−"}
          {Math.abs(localNet)}
        </div>

        {handResult.eliminated_seats.length > 0 && (
          <div className="settlement-card__eliminated">
            {handResult.eliminated_seats.map((s) => `${seatName(seats, s)} 已出局`).join(" · ")}
          </div>
        )}

        {matchOver && (
          <div className="match-over">
            <div className="match-over__seal font-display">
              {matchOver.reason === "ONLY_ONE_LEFT" ? "冠" : matchOver.local_player_rank}
            </div>
            <div className="match-over__text font-display">
              {matchOver.reason === "ONLY_ONE_LEFT"
                ? `${seatName(seats, matchOver.champion_seat ?? -1)} 成为最后的赢家`
                : `你出局了 · 第 ${matchOver.local_player_rank} / ${matchOver.total_players} 名`}
            </div>
            <div className="match-over__hands">共打了 {matchOver.hands_played} 手</div>
          </div>
        )}

        <div className="settlement-card__actions">
          {matchOver ? (
            <button className="action-btn action-btn--raise" onClick={onLeave}>
              退出
            </button>
          ) : (
            <>
              <button className="action-btn action-btn--raise" onClick={onNextHand}>
                立即下一手
              </button>
              <button className="action-btn" onClick={matchStatus === "PAUSED" ? onResume : onPause}>
                {matchStatus === "PAUSED" ? "继续" : "暂停"}
              </button>
              <button className="action-btn" onClick={onLeave}>
                退出
              </button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
