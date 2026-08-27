import { useEffect, useState } from "react";
import type { ActionType, SelfInfo } from "../protocol/types";
import "./ActionBar.css";

interface ActionBarProps {
  self: SelfInfo;
  bigBlind: number;
  totalPot: number;
  pending: boolean;
  onSubmit: (action: ActionType, amount?: number) => void;
}

function clamp(value: number, min: number, max: number) {
  return Math.min(max, Math.max(min, value));
}

export function ActionBar({ self, bigBlind, totalPot, pending, onSubmit }: ActionBarProps) {
  const isMyTurn = self.legal_actions.length > 0;
  const canRaise = self.legal_actions.includes("raise") || self.legal_actions.includes("bet");
  const raiseActionType: ActionType = self.legal_actions.includes("bet") ? "bet" : "raise";

  const [raiseTo, setRaiseTo] = useState(self.min_raise_to);

  useEffect(() => {
    if (isMyTurn && canRaise) {
      setRaiseTo(self.min_raise_to);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [self.seat, self.min_raise_to, self.max_raise_to, isMyTurn]);

  const step = bigBlind > 0 ? bigBlind : 1;
  const disabled = !isMyTurn || pending;

  const canCheck = self.legal_actions.includes("check");
  const canCall = self.legal_actions.includes("call");
  const canFold = self.legal_actions.includes("fold");
  const canAllIn = self.legal_actions.includes("all_in");

  const quickTargets = canRaise
    ? [
        { label: "1/2 底池", value: clamp(Math.round(totalPot / 2), self.min_raise_to, self.max_raise_to) },
        { label: "底池", value: clamp(totalPot, self.min_raise_to, self.max_raise_to) },
      ]
    : [];

  return (
    <div className="action-bar">
      {!isMyTurn && <div className="action-bar__waiting">等待中…</div>}

      {isMyTurn && (
        <>
          <div className="action-bar__buttons">
            {canFold && (
              <button className="action-btn" disabled={disabled} onClick={() => onSubmit("fold")}>
                弃牌
              </button>
            )}
            {canCheck && (
              <button className="action-btn" disabled={disabled} onClick={() => onSubmit("check")}>
                过牌
              </button>
            )}
            {canCall && (
              <button className="action-btn" disabled={disabled} onClick={() => onSubmit("call")}>
                跟注 {self.call_amount}
              </button>
            )}
            {canAllIn && !self.short_all_in_only && (
              <button
                className="action-btn action-btn--allin"
                disabled={disabled}
                onClick={() => onSubmit("all_in")}
              >
                All in {self.all_in_amount}
              </button>
            )}
          </div>

          {self.short_all_in_only ? (
            <div className="action-bar__raise">
              <button
                className="action-btn action-btn--raise"
                disabled={disabled}
                onClick={() => onSubmit("all_in", self.all_in_amount)}
              >
                All in {self.all_in_amount}
              </button>
            </div>
          ) : (
            canRaise && (
              <div className="action-bar__raise">
                <input
                  type="range"
                  min={self.min_raise_to}
                  max={self.max_raise_to}
                  step={step}
                  value={raiseTo}
                  disabled={disabled}
                  onChange={(e) => setRaiseTo(Number(e.target.value))}
                />
                <input
                  type="number"
                  className="action-bar__amount-input font-numeric"
                  min={self.min_raise_to}
                  max={self.max_raise_to}
                  step={1}
                  value={raiseTo}
                  disabled={disabled}
                  onChange={(e) =>
                    setRaiseTo(clamp(Number(e.target.value) || 0, self.min_raise_to, self.max_raise_to))
                  }
                />
                <div className="action-bar__quick">
                  {quickTargets.map((q) => (
                    <button
                      key={q.label}
                      className="action-btn action-btn--quick"
                      disabled={disabled}
                      onClick={() => setRaiseTo(q.value)}
                    >
                      {q.label}
                    </button>
                  ))}
                  <button
                    className="action-btn action-btn--quick"
                    disabled={disabled}
                    onClick={() => setRaiseTo(self.max_raise_to)}
                  >
                    All in
                  </button>
                </div>
                <button
                  className="action-btn action-btn--raise"
                  disabled={disabled}
                  onClick={() => onSubmit(raiseActionType, raiseTo)}
                >
                  加注到 {raiseTo}
                </button>
              </div>
            )
          )}
        </>
      )}
    </div>
  );
}
