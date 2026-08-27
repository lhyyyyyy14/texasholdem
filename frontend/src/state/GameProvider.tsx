import { createContext, useContext, useEffect, useMemo, useReducer, useRef } from "react";
import type { ReactNode } from "react";
import { TableConnection } from "../net/wsClient";
import { EventBus } from "../net/eventBus";
import { fetchSession, clearStoredToken } from "../net/session";
import { PLAYER_TOKEN_STORAGE_KEY } from "../config";
import { gameReducer, initialGameState, type GameState } from "./reducer";
import type { ActionPayload, ActionType, AiType, AnyServerEnvelope } from "../protocol/types";

interface GameContextValue {
  game: GameState;
  eventBus: EventBus;
  getServerNow: () => number;
  commands: {
    sitAi: (seat: number, aiType: AiType) => void;
    removeSeat: (seat: number) => void;
    startMatch: () => void;
    submitAction: (action: ActionType, amount?: number) => void;
    pause: () => void;
    resume: () => void;
    nextHand: () => void;
    leaveMatch: () => void;
    resync: () => void;
  };
  dismissToast: () => void;
}

const GameContext = createContext<GameContextValue | null>(null);

export function GameProvider({ children }: { children: ReactNode }) {
  const [game, dispatch] = useReducer(gameReducer, initialGameState);
  const eventBus = useMemo(() => new EventBus(), []);
  const connectionRef = useRef<TableConnection | null>(null);

  useEffect(() => {
    const conn = new TableConnection(
      () => localStorage.getItem(PLAYER_TOKEN_STORAGE_KEY),
      async () => {
        const session = await fetchSession();
        return session.player_token;
      },
      {
        onStatusChange: (status) => {
          dispatch({ type: "connection_status", status });
          if (status === "closed_duplicate") {
            dispatch({ type: "fatal", kind: "duplicate", message: "此牌桌已在其他标签页打开" });
          } else if (status === "closed_missing_table") {
            dispatch({ type: "fatal", kind: "missing_table", message: "牌桌不存在" });
          }
        },
        onEnvelope: (envelope: AnyServerEnvelope) => {
          switch (envelope.type) {
            case "hello":
              dispatch({ type: "hello", seat: envelope.payload.seat });
              break;
            case "state":
              dispatch({ type: "state", version: envelope.state_version, payload: envelope.payload });
              break;
            case "event":
              eventBus.push(envelope.payload);
              break;
            case "hand_result":
              dispatch({ type: "hand_result", payload: envelope.payload });
              break;
            case "match_over":
              dispatch({ type: "match_over", payload: envelope.payload });
              break;
            case "error":
              dispatch({ type: "server_error", payload: envelope.payload });
              break;
            case "pong":
              break;
          }
        },
      },
    );
    connectionRef.current = conn;

    // 首次进入：没有令牌走新建流程，有令牌走恢复流程（协议 §2.1）。
    (async () => {
      try {
        const existing = localStorage.getItem(PLAYER_TOKEN_STORAGE_KEY);
        if (!existing) {
          await fetchSession();
        }
      } catch {
        dispatch({ type: "fatal", kind: "session_error", message: "无法建立会话，请刷新页面重试" });
        return;
      }
      void conn.connect();
    })();

    return () => {
      conn.destroy();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const value = useMemo<GameContextValue>(() => {
    const send = (type: string, payload: unknown) => connectionRef.current?.send(type, payload);

    return {
      game,
      eventBus,
      getServerNow: () => connectionRef.current?.getServerNow() ?? Date.now(),
      dismissToast: () => dispatch({ type: "toast_dismiss" }),
      commands: {
        sitAi: (seat, ai_type) => send("sit_ai", { seat, ai_type }),
        removeSeat: (seat) => send("remove_seat", { seat }),
        startMatch: () => send("start_match", {}),
        submitAction: (action, amount) => {
          const hand = game.state?.hand;
          if (!hand) return;
          const payload: ActionPayload = {
            hand_id: hand.hand_id,
            state_version: game.stateVersion,
            action,
            amount: amount ?? null,
          };
          dispatch({ type: "pending_command", command: "action" });
          send("action", payload);
        },
        pause: () => send("pause", {}),
        resume: () => send("resume", {}),
        nextHand: () => send("next_hand", {}),
        leaveMatch: () => {
          dispatch({ type: "expect_reset" });
          send("leave_match", {});
        },
        resync: () => send("resync", {}),
      },
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [game, eventBus]);

  return <GameContext.Provider value={value}>{children}</GameContext.Provider>;
}

export function useGame(): GameContextValue {
  const ctx = useContext(GameContext);
  if (!ctx) throw new Error("useGame 必须在 GameProvider 内使用");
  return ctx;
}

/** close 4001 兜底：清空本地令牌，强制走新建会话流程。供未来扩展调用。 */
export function forgetSession() {
  clearStoredToken();
}
