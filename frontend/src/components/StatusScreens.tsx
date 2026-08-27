import "./StatusScreens.css";

export function LoadingScreen() {
  return (
    <div className="status-screen">
      <div className="status-screen__title font-display">AI POKER ARENA</div>
      <div className="status-screen__message">正在入座…</div>
    </div>
  );
}

export function FatalScreen({ message }: { message: string }) {
  return (
    <div className="status-screen">
      <div className="status-screen__title font-display">AI POKER ARENA</div>
      <div className="status-screen__message status-screen__message--error">{message}</div>
    </div>
  );
}
