import { GameProvider, useGame } from "./state/GameProvider";
import { TableView } from "./components/TableView";
import { LoadingScreen, FatalScreen } from "./components/StatusScreens";

function AppInner() {
  const { game } = useGame();

  if (game.fatal) {
    return <FatalScreen message={game.fatal.message} />;
  }
  if (!game.hasReceivedFirstState || !game.state) {
    return <LoadingScreen />;
  }
  return <TableView />;
}

function App() {
  return (
    <GameProvider>
      <AppInner />
    </GameProvider>
  );
}

export default App;
