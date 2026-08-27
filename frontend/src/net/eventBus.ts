import { EVENT_QUEUE_DROP_SEC } from "../config";
import type { TableEventEnvelope } from "../protocol/types";

type Listener = (event: TableEventEnvelope) => void;

/**
 * `event` 流仅用于动画提示，可随时丢弃（协议 §3、§10.2）。
 * 这里做最基础的排队播放：按到达顺序小间隔投递给订阅者；
 * 若队首事件已经积压超过 1.5 秒，直接丢弃整条队列，对齐到最新 state。
 */
export class EventBus {
  private queue: { env: TableEventEnvelope; receivedAt: number }[] = [];
  private listeners = new Set<Listener>();
  private timer: number | undefined;

  push(env: TableEventEnvelope) {
    this.queue.push({ env, receivedAt: Date.now() });
    this.pump();
  }

  subscribe(fn: Listener): () => void {
    this.listeners.add(fn);
    return () => this.listeners.delete(fn);
  }

  reset() {
    this.queue = [];
    if (this.timer !== undefined) {
      window.clearTimeout(this.timer);
      this.timer = undefined;
    }
  }

  private pump() {
    if (this.timer !== undefined) return;
    const step = () => {
      this.timer = undefined;
      if (this.queue.length === 0) return;

      const oldest = this.queue[0];
      if (Date.now() - oldest.receivedAt > EVENT_QUEUE_DROP_SEC * 1000) {
        this.queue = [];
        return;
      }

      const item = this.queue.shift()!;
      this.listeners.forEach((fn) => fn(item.env));
      if (this.queue.length > 0) {
        this.timer = window.setTimeout(step, 200);
      }
    };
    step();
  }
}
