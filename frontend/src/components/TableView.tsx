import { useState } from "react";
import { useGame } from "../state/GameProvider";
import { Seat } from "./Seat";
import { CommunityCards } from "./CommunityCards";
import { ActionBar } from "./ActionBar";
import { StatusBar } from "./StatusBar";
import { AiSelectModal } from "./AiSelectModal";
import { SeatMenu } from "./SeatMenu";
import { SettlementOverlay } from "./SettlementOverlay";
import { Toast } from "./Toast";
import { seatPosition, seatToViewIndex } from "../utils/seatLayout";
import type { AiType, Seat as SeatData } from "../protocol/types";
import { isDeepSeekAi } from "../utils/ai";
import "./TableView.css";

type ModalState = { kind: "add"; seat: number } | { kind: "menu"; seat: number } | null;

const START_BLOCKED_LABEL: Record<string, string> = {
  NEED_MORE_PLAYERS: "至少需要3名参与者",
  MATCH_ALREADY_RUNNING: "比赛已在进行",
};

export function TableView() {
  const { game, getServerNow, commands, dismissToast } = useGame();
  const [modal, setModal] = useState<ModalState>(null);

  const state = game.state!;
  const { table, seats, hand, self } = state;
  const localSeat = self.seat;

  const activeSeat: SeatData | undefined =
    modal && modal.kind === "menu" ? seats.find((s) => s.seat === modal.seat) : undefined;

  function handlePickAi(aiType: AiType) {
    if (!modal) return;
    commands.sitAi(modal.seat, aiType);
    setModal(null);
  }

  function handleRemove(seat: number) {
    commands.removeSeat(seat);
    setModal(null);
  }

  function handleReplace(seat: number) {
    commands.removeSeat(seat);
    setModal({ kind: "add", seat });
  }

  const settlementVisible =
    !!game.handResult && (game.handResult.hand_id === hand?.hand_id || !!game.matchOver);

  return (
    <div className="table-view">
      <StatusBar
        handNumber={table.hand_number}
        smallBlind={table.config.small_blind}
        bigBlind={table.config.big_blind}
        matchStatus={table.match_status}
        connectionStatus={game.connection === "idle" ? "connecting" : game.connection}
        onExit={commands.leaveMatch}
      />

      <div className="table-oval-wrap">
        <div className="table-oval bordered-panel">
          {seats.map((seat) => {
            const viewIndex = seatToViewIndex(seat.seat, localSeat);
            const totalTimeoutSec =
              seat.player_type === "LOCAL_HUMAN"
                ? table.config.local_action_timeout_sec
                : isDeepSeekAi(seat.ai_type)
                  ? table.config.llm_action_timeout_sec
                  : table.config.ai_action_timeout_sec;
            return (
              <Seat
                key={seat.seat}
                seat={seat}
                position={seatPosition(viewIndex)}
                isLocalSeat={seat.seat === localSeat}
                matchStatus={table.match_status}
                deadlineAt={hand?.deadline_at ?? null}
                totalTimeoutSec={totalTimeoutSec}
                getServerNow={getServerNow}
                onOpenEmpty={(s) => setModal({ kind: "add", seat: s })}
                onOpenOccupiedMenu={(s) => setModal({ kind: "menu", seat: s })}
              />
            );
          })}

          {hand && <CommunityCards cards={hand.community_cards} totalPot={hand.total_pot} />}
        </div>
      </div>

      {table.match_status === "SETUP" && (
        <div className="start-panel">
          <button
            className="action-btn action-btn--raise start-panel__btn"
            disabled={!table.can_start}
            onClick={commands.startMatch}
          >
            开始游戏
          </button>
          {!table.can_start && table.start_blocked_reason && (
            <div className="start-panel__hint">{START_BLOCKED_LABEL[table.start_blocked_reason]}</div>
          )}
        </div>
      )}

      {table.match_status !== "SETUP" && hand && (
        <ActionBar
          self={self}
          bigBlind={table.config.big_blind}
          totalPot={hand.total_pot}
          pending={game.pendingCommand === "action"}
          onSubmit={commands.submitAction}
        />
      )}

      {modal?.kind === "add" && (
        <AiSelectModal
          seat={modal.seat}
          deepSeekConfigured={table.config.ai_capabilities.deepseek.configured}
          onPick={handlePickAi}
          onClose={() => setModal(null)}
        />
      )}

      {modal?.kind === "menu" && activeSeat && (
        <SeatMenu
          seat={activeSeat}
          onReplace={() => handleReplace(modal.seat)}
          onRemove={() => handleRemove(modal.seat)}
          onClose={() => setModal(null)}
        />
      )}

      {settlementVisible && game.handResult && (
        <SettlementOverlay
          handResult={game.handResult}
          matchOver={game.matchOver}
          seats={seats}
          localSeat={localSeat}
          matchStatus={table.match_status === "PAUSED" ? "PAUSED" : "RUNNING"}
          getServerNow={getServerNow}
          onNextHand={commands.nextHand}
          onPause={commands.pause}
          onResume={commands.resume}
          onLeave={commands.leaveMatch}
        />
      )}

      {game.toast && <Toast toast={game.toast} onDismiss={dismissToast} />}
    </div>
  );
}
