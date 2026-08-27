import type { AiType } from "../protocol/types";

export interface AiMeta {
  aiType: AiType;
  code: string; // 英文代号，如 "THE DEACON"
  codeShort: string; // 座位上展示用的缩写，取首个单词
  suitSymbol: string;
  chineseName: string;
  description: string;
}

/** §8.2 定稿文案，前端不得自行改写。 */
export const AI_META: Record<AiType, AiMeta> = {
  TIGHT: {
    aiType: "TIGHT",
    code: "THE DEACON",
    codeShort: "DEACON",
    suitSymbol: "♠",
    chineseName: "执事",
    description: "只等好牌，从不冒险",
  },
  MANIAC: {
    aiType: "MANIAC",
    code: "MAD DOG",
    codeShort: "MAD",
    suitSymbol: "♥",
    chineseName: "疯狗",
    description: "逢牌必加，诈唬成瘾",
  },
  FISH: {
    aiType: "FISH",
    code: "GREENHORN",
    codeShort: "GREENHORN",
    suitSymbol: "♦",
    chineseName: "生瓜蛋",
    description: "见牌就跟，不懂收手",
  },
  GTO: {
    aiType: "GTO",
    code: "THE SURVEYOR",
    codeShort: "SURVEYOR",
    suitSymbol: "♣",
    chineseName: "测绘师",
    description: "按概率出牌，滴水不漏",
  },
  DS_MARSHAL: {
    aiType: "DS_MARSHAL",
    code: "THE MARSHAL",
    codeShort: "MARSHAL",
    suitSymbol: "★",
    chineseName: "警长",
    description: "稳健执法，重视价值与纪律",
  },
  DS_OUTLAW: {
    aiType: "DS_OUTLAW",
    code: "THE OUTLAW",
    codeShort: "OUTLAW",
    suitSymbol: "☠",
    chineseName: "亡命徒",
    description: "宽范围施压，敢于诈唬",
  },
  DS_PROSPECTOR: {
    aiType: "DS_PROSPECTOR",
    code: "THE PROSPECTOR",
    codeShort: "PROSPECTOR",
    suitSymbol: "⛏",
    chineseName: "淘金客",
    description: "观察局势，寻找对手漏洞",
  },
};

export const AI_TYPE_ORDER: AiType[] = [
  "TIGHT",
  "MANIAC",
  "FISH",
  "GTO",
  "DS_MARSHAL",
  "DS_OUTLAW",
  "DS_PROSPECTOR",
];

export const isDeepSeekAi = (type: AiType | null): boolean => type?.startsWith("DS_") ?? false;
