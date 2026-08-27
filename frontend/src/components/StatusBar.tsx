import { useState } from "react";
import type { ConnectionStatus } from "../net/wsClient";
import type { MatchStatus } from "../protocol/types";
import "./StatusBar.css";

interface StatusBarProps {
  handNumber: number;
  smallBlind: number;
  bigBlind: number;
  matchStatus: MatchStatus;
  connectionStatus: ConnectionStatus;
  onExit: () => void;
}

const MATCH_STATUS_LABEL: Record<MatchStatus, string> = {
  SETUP: "准备中",
  RUNNING: "进行中",
  PAUSED: "已暂停",
};

const CONNECTION_LABEL: Record<ConnectionStatus, string> = {
  connecting: "连接中",
  open: "已连接",
  reconnecting: "连接中断",
  closed_duplicate: "已在其他标签页打开",
  closed_missing_table: "牌桌不存在",
  closed_fatal: "连接失败",
};

export function StatusBar({
  handNumber,
  smallBlind,
  bigBlind,
  matchStatus,
  connectionStatus,
  onExit,
}: StatusBarProps) {
  const [confirming, setConfirming] = useState(false);

  return (
    <header className="status-bar">
      <div className="status-bar__group">
        {matchStatus !== "SETUP" && <span className="status-bar__item">第 {handNumber} 手</span>}
        {matchStatus !== "SETUP" && (
          <span className="status-bar__item font-numeric">
            {smallBlind}/{bigBlind}
          </span>
        )}
        <span className="status-bar__item">{MATCH_STATUS_LABEL[matchStatus]}</span>
      </div>

      <div className="status-bar__group">
        <span
          className={`status-bar__dot ${connectionStatus === "open" ? "status-bar__dot--ok" : "status-bar__dot--bad"}`}
          aria-hidden
        />
        <span className="status-bar__item">{CONNECTION_LABEL[connectionStatus]}</span>

        {confirming ? (
          <span className="status-bar__confirm">
            确定退出？
            <button className="status-bar__confirm-btn" onClick={onExit}>
              确定
            </button>
            <button className="status-bar__confirm-btn" onClick={() => setConfirming(false)}>
              取消
            </button>
          </span>
        ) : (
          <button className="status-bar__exit" onClick={() => setConfirming(true)}>
            退出
          </button>
        )}
      </div>
    </header>
  );
}
