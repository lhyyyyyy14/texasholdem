import { AI_META } from "../utils/ai";
import type { Seat } from "../protocol/types";
import "./AiSelectModal.css";
import "./SeatMenu.css";

interface SeatMenuProps {
  seat: Seat;
  onReplace: () => void;
  onRemove: () => void;
  onClose: () => void;
}

/** 已占用座位（SETUP 阶段）点击后弹出的「移除 / 更换」菜单（前端需求 §6）。 */
export function SeatMenu({ seat, onReplace, onRemove, onClose }: SeatMenuProps) {
  const meta = seat.ai_type ? AI_META[seat.ai_type] : null;
  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="seat-menu bordered-panel" onClick={(e) => e.stopPropagation()} role="dialog">
        <h2 className="seat-menu__title font-display">
          座位 {seat.seat} · {meta?.chineseName ?? seat.display_name}
        </h2>
        <button className="seat-menu__btn" onClick={onReplace}>
          更换 AI
        </button>
        <button className="seat-menu__btn seat-menu__btn--danger" onClick={onRemove}>
          移除
        </button>
        <button className="ai-modal__cancel" onClick={onClose}>
          取消
        </button>
      </div>
    </div>
  );
}
