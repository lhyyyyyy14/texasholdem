/**
 * 座位号 → 屏幕位置映射（前端需求 §5.2）。
 * viewIndex = (seat - localSeat + 8) % 8，0 = 正下方，顺时针递增，
 * 但视觉上从正下方出发先向左（逆时针视觉方向），符合“下家在左手边”的直觉。
 */
export function seatToViewIndex(seat: number, localSeat: number): number {
  return (seat - localSeat + 8) % 8;
}

/** viewIndex → 角度（度），以正下方为 0°，顺时针为正（对应文档 §5.2 表格）。 */
const VIEW_INDEX_ANGLE_DEG: number[] = [0, 45, 90, 135, 180, 225, 270, 315];

export function viewIndexToAngleDeg(viewIndex: number): number {
  return VIEW_INDEX_ANGLE_DEG[viewIndex % 8];
}

export interface SeatPosition {
  /** 相对牌桌容器的百分比坐标，配合 CSS `left/top` + `translate(-50%,-50%)` 使用 */
  leftPct: number;
  topPct: number;
}

/**
 * 由椭圆参数方程算出座位槽位坐标。
 * angle=0 → 正下方 (50, 50+ry)；angle=90 → 正左 (50-rx, 50)；
 * angle=180 → 正上 (50, 50-ry)；angle=270 → 正右 (50+rx, 50)。
 * 即角度按“从下方出发先向左转”的方向递增，与文档角度定义一致。
 */
export function seatPosition(viewIndex: number, radiusXPct = 43, radiusYPct = 37): SeatPosition {
  const angleRad = (viewIndexToAngleDeg(viewIndex) * Math.PI) / 180;
  const leftPct = 50 - radiusXPct * Math.sin(angleRad);
  const topPct = 50 + radiusYPct * Math.cos(angleRad);
  return { leftPct, topPct };
}
