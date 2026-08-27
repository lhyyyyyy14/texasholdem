import { useEffect, useState } from "react";

/**
 * 基于服务端绝对时间戳 `deadlineIso` 与校准后的时钟偏移计算剩余毫秒数。
 * 仅用于显示，倒计时归零后前端绝不主动提交任何行动（协议 §10.4）。
 */
export function useDeadline(deadlineIso: string | null, getServerNow: () => number) {
  const [msLeft, setMsLeft] = useState<number | null>(() =>
    deadlineIso ? Date.parse(deadlineIso) - getServerNow() : null,
  );

  useEffect(() => {
    if (!deadlineIso) {
      setMsLeft(null);
      return;
    }
    const deadlineMs = Date.parse(deadlineIso);
    const tick = () => setMsLeft(deadlineMs - getServerNow());
    tick();
    const id = window.setInterval(tick, 250);
    return () => window.clearInterval(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [deadlineIso]);

  return {
    msLeft,
    secondsLeft: msLeft === null ? null : Math.max(0, Math.ceil(msLeft / 1000)),
    expired: msLeft !== null && msLeft <= 0,
  };
}
