import { PING_INTERVAL_MS, PING_MISS_LIMIT, RECONNECT_DELAYS_MS, TABLE_ID, WS_BASE } from "../config";
import type { AnyServerEnvelope } from "../protocol/types";
import { uuidv4 } from "./uuid";

export type ConnectionStatus =
  | "connecting" // 首次连接中
  | "open" // 已收到 hello，正常
  | "reconnecting" // 断线后指数退避重连中
  | "closed_duplicate" // close 4009：被新连接接管，不重连
  | "closed_missing_table" // close 4004：table_id 不存在，不重连
  | "closed_fatal"; // 其他不可恢复错误

interface TableConnectionHandlers {
  onEnvelope: (envelope: AnyServerEnvelope) => void;
  onStatusChange: (status: ConnectionStatus) => void;
}

/**
 * 单个牌桌 WebSocket 连接的生命周期管理：
 * - 指数退避重连（1/2/4/8s 上限，无限重试）
 * - close 4001 → 重新换令牌重连；4009/4004 → 不重连
 * - 20s 心跳，连续 3 次无 pong 视为断线
 * - 用服务端 server_time 校准本地时钟偏移，供倒计时使用
 */
export class TableConnection {
  private ws: WebSocket | null = null;
  private reconnectAttempt = 0;
  private reconnectTimer: number | undefined;
  private pingTimer: number | undefined;
  private pingMisses = 0;
  private manuallyClosed = false;
  private needsNewToken = false;
  private clockOffsetMs = 0;
  private getStoredToken: () => string | null;
  private refetchToken: () => Promise<string>;
  private handlers: TableConnectionHandlers;

  constructor(
    getStoredToken: () => string | null,
    refetchToken: () => Promise<string>,
    handlers: TableConnectionHandlers,
  ) {
    this.getStoredToken = getStoredToken;
    this.refetchToken = refetchToken;
    this.handlers = handlers;
  }

  async connect(): Promise<void> {
    this.manuallyClosed = false;
    this.handlers.onStatusChange(this.reconnectAttempt === 0 ? "connecting" : "reconnecting");

    let token: string;
    try {
      if (this.needsNewToken || !this.getStoredToken()) {
        token = await this.refetchToken();
        this.needsNewToken = false;
      } else {
        token = this.getStoredToken()!;
      }
    } catch {
      this.scheduleReconnect();
      return;
    }

    const url = `${WS_BASE}/ws/table/${TABLE_ID}?token=${encodeURIComponent(token)}`;
    let ws: WebSocket;
    try {
      ws = new WebSocket(url);
    } catch {
      this.scheduleReconnect();
      return;
    }
    this.ws = ws;

    ws.onopen = () => {
      this.reconnectAttempt = 0;
      this.startPing();
    };
    ws.onmessage = (ev) => this.handleMessage(ev.data);
    ws.onclose = (ev) => this.handleClose(ev);
    ws.onerror = () => {
      /* 后续 onclose 会触发，这里无需重复处理 */
    };
  }

  destroy(): void {
    this.manuallyClosed = true;
    this.stopPing();
    if (this.reconnectTimer) window.clearTimeout(this.reconnectTimer);
    this.ws?.close();
    this.ws = null;
  }

  /** 发送命令信封，返回生成的 message_id。 */
  send(type: string, payload: unknown): string {
    const message_id = uuidv4();
    const msg = { message_id, type, payload };
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(msg));
    }
    return message_id;
  }

  /** 校准后的“服务端当前时间”估计值（毫秒时间戳）。 */
  getServerNow(): number {
    return Date.now() + this.clockOffsetMs;
  }

  private handleMessage(raw: string) {
    let env: AnyServerEnvelope;
    try {
      env = JSON.parse(raw) as AnyServerEnvelope;
    } catch {
      return;
    }

    if (env.type === "hello") {
      this.calibrate(env.server_time);
      this.handlers.onStatusChange("open");
    } else if (env.type === "pong") {
      this.calibrate(env.payload.server_time);
      this.pingMisses = 0;
    } else if (env.type === "state") {
      this.calibrate(env.server_time);
    }

    this.handlers.onEnvelope(env);
  }

  private calibrate(serverTimeIso: string) {
    const parsed = Date.parse(serverTimeIso);
    if (!Number.isNaN(parsed)) {
      this.clockOffsetMs = parsed - Date.now();
    }
  }

  private startPing() {
    this.stopPing();
    this.pingMisses = 0;
    this.pingTimer = window.setInterval(() => {
      this.pingMisses += 1;
      if (this.pingMisses > PING_MISS_LIMIT) {
        this.ws?.close();
        return;
      }
      this.send("ping", {});
    }, PING_INTERVAL_MS);
  }

  private stopPing() {
    if (this.pingTimer !== undefined) {
      window.clearInterval(this.pingTimer);
      this.pingTimer = undefined;
    }
  }

  private handleClose(ev: CloseEvent) {
    this.stopPing();
    if (this.manuallyClosed) return;

    if (ev.code === 4009) {
      this.handlers.onStatusChange("closed_duplicate");
      return;
    }
    if (ev.code === 4004) {
      this.handlers.onStatusChange("closed_missing_table");
      return;
    }
    if (ev.code === 4001) {
      this.needsNewToken = true;
    }
    this.scheduleReconnect();
  }

  private scheduleReconnect() {
    this.handlers.onStatusChange("reconnecting");
    const delay = RECONNECT_DELAYS_MS[Math.min(this.reconnectAttempt, RECONNECT_DELAYS_MS.length - 1)];
    this.reconnectAttempt += 1;
    this.reconnectTimer = window.setTimeout(() => {
      void this.connect();
    }, delay);
  }
}
