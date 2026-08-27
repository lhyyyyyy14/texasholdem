import { AI_META, AI_TYPE_ORDER } from "../utils/ai";
import type { AiType } from "../protocol/types";
import "./AiSelectModal.css";

interface AiSelectModalProps {
  seat: number;
  deepSeekConfigured: boolean;
  onPick: (aiType: AiType) => void;
  onClose: () => void;
}

/** 空座位点击后弹出的对手选择弹窗（前端需求 §6、前端风格.md §4.4）。 */
export function AiSelectModal({ seat, deepSeekConfigured, onPick, onClose }: AiSelectModalProps) {
  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div
        className="ai-modal bordered-panel"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-label={`选择对手 · 座位 ${seat}`}
      >
        <h2 className="ai-modal__title font-display">选择对手 · 座位 {seat}</h2>
        <div className="ai-modal__grid">
          {AI_TYPE_ORDER.map((type) => {
            const meta = AI_META[type];
            const disabled = type.startsWith("DS_") && !deepSeekConfigured;
            return (
              <button key={type} className="opponent-card" disabled={disabled} onClick={() => onPick(type)}>
                <div className="opponent-card__badge">{meta.suitSymbol}</div>
                <div className="opponent-card__code">{meta.code}</div>
                <div className="opponent-card__name">{meta.chineseName}</div>
                <div className="opponent-card__desc">{meta.description}</div>
                {disabled && <div className="opponent-card__unavailable">未配置 DeepSeek API</div>}
              </button>
            );
          })}
        </div>
        <button className="ai-modal__cancel" onClick={onClose}>
          取消
        </button>
      </div>
    </div>
  );
}
