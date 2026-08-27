import type {
  ErrorPayload,
  HandResultPayload,
  MatchOverPayload,
  StatePayload,
} from "../protocol/types";
import type { ConnectionStatus } from "../net/wsClient";

export interface ToastInfo {
  id: string;
  message: string;
  code: string;
  retryable: boolean;
}

export type FatalKind = "duplicate" | "missing_table" | "session_error";

export interface GameState {
  connection: ConnectionStatus | "idle";
  fatal: { kind: FatalKind; message: string } | null;
  toast: ToastInfo | null;
  hasReceivedFirstState: boolean;
  state: StatePayload | null;
  stateVersion: number;
  handResult: HandResultPayload | null;
  matchOver: MatchOverPayload | null;
  pendingCommand: string | null;
  localSeat: number | null;
}

export const initialGameState: GameState = {
  connection: "idle",
  fatal: null,
  toast: null,
  hasReceivedFirstState: false,
  state: null,
  stateVersion: -1,
  handResult: null,
  matchOver: null,
  pendingCommand: null,
  localSeat: null,
};

export type GameAction =
  | { type: "connection_status"; status: ConnectionStatus }
  | { type: "fatal"; kind: FatalKind; message: string }
  | { type: "hello"; seat: number }
  | { type: "state"; version: number; payload: StatePayload }
  | { type: "hand_result"; payload: HandResultPayload }
  | { type: "match_over"; payload: MatchOverPayload }
  | { type: "server_error"; payload: ErrorPayload }
  | { type: "toast_dismiss" }
  | { type: "pending_command"; command: string | null }
  | { type: "expect_reset" };

export function gameReducer(state: GameState, action: GameAction): GameState {
  switch (action.type) {
    case "connection_status":
      return { ...state, connection: action.status };

    case "fatal":
      return { ...state, fatal: { kind: action.kind, message: action.message } };

    case "hello":
      return { ...state, localSeat: action.seat };

    case "state": {
      // 协议 §3.3：丢弃 state_version 小于等于当前已应用值的 state。
      if (action.version <= state.stateVersion) {
        return state;
      }
      const matchStatusChangedToSetup =
        action.payload.table.match_status === "SETUP" && action.payload.hand === null;
      return {
        ...state,
        hasReceivedFirstState: true,
        state: action.payload,
        stateVersion: action.version,
        pendingCommand: null,
        // 回到 SETUP（新一局或 leave_match 后）意味着上一手的结算信息已经过期。
        handResult: matchStatusChangedToSetup ? null : state.handResult,
        matchOver: matchStatusChangedToSetup ? null : state.matchOver,
      };
    }

    case "hand_result":
      return { ...state, handResult: action.payload };

    case "match_over":
      return { ...state, matchOver: action.payload };

    case "server_error":
      return {
        ...state,
        pendingCommand: null,
        toast: {
          id: `${action.payload.in_reply_to ?? "err"}-${action.payload.code}-${Date.now()}`,
          message: action.payload.message,
          code: action.payload.code,
          retryable: action.payload.retryable,
        },
      };

    case "toast_dismiss":
      return { ...state, toast: null };

    case "pending_command":
      return { ...state, pendingCommand: action.command };

    case "expect_reset":
      // leave_match 会让服务端把 state_version 归零；提前放开版本闸门，
      // 避免下一条 state（版本更小）被误判为过期而丢弃。
      return { ...state, stateVersion: -1 };

    default:
      return state;
  }
}
