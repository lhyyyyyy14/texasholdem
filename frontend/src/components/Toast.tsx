import { useEffect } from "react";
import type { ToastInfo } from "../state/reducer";
import "./Toast.css";

interface ToastProps {
  toast: ToastInfo;
  onDismiss: () => void;
}

export function Toast({ toast, onDismiss }: ToastProps) {
  useEffect(() => {
    const id = window.setTimeout(onDismiss, 4000);
    return () => window.clearTimeout(id);
  }, [toast.id, onDismiss]);

  return (
    <div className="toast" role="alert">
      <span className="toast__message">{toast.message}</span>
      <button className="toast__close" onClick={onDismiss} aria-label="关闭提示">
        ×
      </button>
    </div>
  );
}
