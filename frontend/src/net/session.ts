import { API_BASE, PLAYER_TOKEN_STORAGE_KEY } from "../config";
import type { SessionResponse } from "../protocol/types";

/**
 * 协议 §2.1：POST /api/session。
 * 首次进入不带 player_token；已有令牌则带上尝试恢复。
 */
export async function fetchSession(): Promise<SessionResponse> {
  const existingToken = localStorage.getItem(PLAYER_TOKEN_STORAGE_KEY);

  const res = await fetch(`${API_BASE}/api/session`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(existingToken ? { player_token: existingToken } : {}),
  });

  if (!res.ok) {
    throw new Error(`会话建立失败：HTTP ${res.status}`);
  }

  const data = (await res.json()) as SessionResponse;
  localStorage.setItem(PLAYER_TOKEN_STORAGE_KEY, data.player_token);
  return data;
}

export function clearStoredToken() {
  localStorage.removeItem(PLAYER_TOKEN_STORAGE_KEY);
}
