/**
 * 后端地址配置。默认取当前页面的 host，可通过 Vite 环境变量覆盖，
 * 便于本地开发时指向单独跑在别的端口上的后端。
 *
 * VITE_API_BASE: 例如 "http://localhost:8000"
 * VITE_WS_BASE:  例如 "ws://localhost:8000"（省略时由 VITE_API_BASE 推导）
 */

const apiBaseFromEnv = import.meta.env.VITE_API_BASE as string | undefined;
const wsBaseFromEnv = import.meta.env.VITE_WS_BASE as string | undefined;

export const API_BASE = apiBaseFromEnv ?? "";

export const WS_BASE =
  wsBaseFromEnv ??
  (apiBaseFromEnv
    ? apiBaseFromEnv.replace(/^http/, "ws")
    : `${window.location.protocol === "https:" ? "wss" : "ws"}://${window.location.host}`);

export const TABLE_ID = "local";

export const PLAYER_TOKEN_STORAGE_KEY = "poker_player_token";

/** 心跳间隔（ms），协议 §4.10 */
export const PING_INTERVAL_MS = 20_000;
/** 连续多少次未收到 pong 视为断线 */
export const PING_MISS_LIMIT = 3;

/** 重连指数退避序列（ms），协议 §2.3 */
export const RECONNECT_DELAYS_MS = [1000, 2000, 4000, 8000];

/** event 动画队列积压丢弃阈值（秒），协议 §10.2 */
export const EVENT_QUEUE_DROP_SEC = 1.5;
