/**
 * 前后端通信协议 V1.0 —— 类型定义。
 * 字段名 / 枚举值均与《前后端通信协议 V1.0.md》保持一致，大小写敏感。
 * 本文件只做类型声明，不包含任何规则推导逻辑。
 */

export type AiType =
  | "TIGHT"
  | "MANIAC"
  | "FISH"
  | "GTO"
  | "DS_MARSHAL"
  | "DS_OUTLAW"
  | "DS_PROSPECTOR";

export type PlayerType = "LOCAL_HUMAN" | "AI" | "REMOTE_HUMAN" | null;

export type MatchStatus = "SETUP" | "RUNNING" | "PAUSED";

export type SeatStatus = "EMPTY" | "ACTIVE" | "FOLDED" | "ALL_IN" | "ELIMINATED";

export type HandStage =
  | "PRE_FLOP"
  | "FLOP"
  | "TURN"
  | "RIVER"
  | "SHOWDOWN"
  | "SETTLED"
  | string; // 服务端可能下发文档未穷举的中间态，前端按未知态兜底展示

export type ActionType = "fold" | "check" | "call" | "bet" | "raise" | "all_in";

export type PotAwardKind = "WIN" | "SPLIT" | "ODD_CHIP" | "REFUND";

export type HandRank =
  | "ROYAL_FLUSH"
  | "STRAIGHT_FLUSH"
  | "FOUR_OF_A_KIND"
  | "FULL_HOUSE"
  | "FLUSH"
  | "STRAIGHT"
  | "THREE_OF_A_KIND"
  | "TWO_PAIR"
  | "ONE_PAIR"
  | "HIGH_CARD";

export type StartBlockedReason = "NEED_MORE_PLAYERS" | "MATCH_ALREADY_RUNNING" | null;

export type MatchOverReason = "ONLY_ONE_LEFT" | "LOCAL_PLAYER_BUSTED";

export type LastActionReason = "TIMEOUT" | "AGENT_ERROR" | "INVALID_AGENT_ACTION" | null;

/** 两字符牌面记法，如 "As" "Th" "2c"；"??" 表示不可见；数组本身可能为 null。 */
export type CardCode = string;

export interface LastAction {
  action: ActionType;
  amount: number | null;
  reason: LastActionReason;
}

export interface Seat {
  seat: number;
  occupied: boolean;
  player_id: string | null;
  player_type: PlayerType;
  ai_type: AiType | null;
  display_name: string | null;
  stack: number;
  street_committed: number;
  hand_committed: number;
  status: SeatStatus;
  is_button: boolean;
  is_small_blind: boolean;
  is_big_blind: boolean;
  is_acting: boolean;
  hole_cards: [CardCode, CardCode] | null;
  last_action: LastAction | null;
}

export interface TableConfig {
  initial_stack: number;
  small_blind: number;
  big_blind: number;
  ante: number;
  min_players: number;
  max_players: number;
  local_action_timeout_sec: number;
  ai_action_timeout_sec: number;
  ai_min_think_ms: number;
  next_hand_delay_sec: number;
  llm_action_timeout_sec: number;
  ai_capabilities: {
    rule: AiType[];
    deepseek: {
      configured: boolean;
      model: "deepseek-v4-flash";
      available_types: AiType[];
    };
  };
}

export interface TableInfo {
  table_id: string;
  match_status: MatchStatus;
  can_start: boolean;
  start_blocked_reason: StartBlockedReason;
  hand_number: number;
  config: TableConfig;
}

export interface Pot {
  index: number;
  amount: number;
  eligible_seats: number[];
}

export interface HandInfo {
  hand_id: string;
  stage: HandStage;
  community_cards: CardCode[];
  pots: Pot[];
  total_pot: number;
  current_bet: number;
  min_raise_increment: number;
  button_seat: number | null;
  small_blind_seat: number | null;
  big_blind_seat: number | null;
  acting_seat: number | null;
  deadline_at: string | null;
  settlement_window: boolean;
  next_hand_at?: string | null;
}

export interface SelfInfo {
  seat: number;
  player_id: string;
  legal_actions: ActionType[];
  to_call: number;
  call_amount: number;
  min_raise_to: number;
  max_raise_to: number;
  short_all_in_only: boolean;
  all_in_amount: number;
}

export interface StatePayload {
  table: TableInfo;
  seats: Seat[]; // 长度恒为 8
  hand: HandInfo | null; // SETUP 时为 null
  self: SelfInfo;
}

/* ---------------- 事件信封 ---------------- */

export interface ServerEnvelope<TType extends string, TPayload> {
  type: TType;
  table_id: string;
  game_id: string | null;
  hand_id: string | null;
  state_version: number;
  server_time: string;
  in_reply_to: string | null;
  payload: TPayload;
}

export interface HelloPayload {
  player_id: string;
  seat: number;
  protocol_version: string;
  resumed: boolean;
}

export interface PotWinner {
  seat: number;
  amount: number;
  kind: PotAwardKind;
}

export interface HandResultPot {
  index: number;
  amount: number;
  eligible_seats: number[];
  winners: PotWinner[];
}

export interface HandResultReveal {
  seat: number;
  hole_cards: [CardCode, CardCode];
  hand_rank: HandRank;
  hand_name: string;
  best_five: CardCode[];
}

export interface HandResultPayload {
  hand_id: string;
  hand_number: number;
  went_to_showdown: boolean;
  community_cards: CardCode[];
  reveals: HandResultReveal[];
  pots: HandResultPot[];
  refunds: { seat: number; amount: number }[];
  net_change: Record<string, number>;
  eliminated_seats: number[];
  next_hand_at: string | null;
}

export interface MatchOverPayload {
  reason: MatchOverReason;
  champion_seat: number | null;
  local_player_rank: number;
  total_players: number;
  hands_played: number;
}

export interface ErrorPayload {
  code: string;
  message: string;
  in_reply_to: string | null;
  state_version: number;
  retryable: boolean;
}

export interface PongPayload {
  server_time: string;
}

export type EventKind =
  | "hand_started"
  | "blinds_posted"
  | "hole_cards_dealt"
  | "community_dealt"
  | "player_action"
  | "pot_collected"
  | "showdown_revealed"
  | "pot_awarded"
  | "player_eliminated";

export interface TableEventEnvelope {
  seq: number;
  kind: EventKind;
  data: unknown;
}

export type AnyServerEnvelope =
  | ServerEnvelope<"hello", HelloPayload>
  | ServerEnvelope<"state", StatePayload>
  | ServerEnvelope<"event", TableEventEnvelope>
  | ServerEnvelope<"hand_result", HandResultPayload>
  | ServerEnvelope<"match_over", MatchOverPayload>
  | ServerEnvelope<"error", ErrorPayload>
  | ServerEnvelope<"pong", PongPayload>;

/* ---------------- 客户端命令 ---------------- */

export interface ClientEnvelope<TPayload = Record<string, never>> {
  message_id: string;
  type: string;
  payload: TPayload;
}

export interface SitAiPayload {
  seat: number;
  ai_type: AiType;
}

export interface RemoveSeatPayload {
  seat: number;
}

export interface ActionPayload {
  hand_id: string;
  state_version: number;
  action: ActionType;
  amount?: number | null;
}

export interface SessionResponse {
  player_token: string;
  player_id: string;
  table_id: string;
  resumed: boolean;
}
