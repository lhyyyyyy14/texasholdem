import { Card } from "./Card";
import { PotSeal } from "./PotSeal";
import type { CardCode } from "../protocol/types";
import "./CommunityCards.css";

interface CommunityCardsProps {
  cards: CardCode[];
  totalPot: number;
}

export function CommunityCards({ cards, totalPot }: CommunityCardsProps) {
  const slots: (CardCode | null)[] = [0, 1, 2, 3, 4].map((i) => cards[i] ?? null);

  return (
    <div className="community">
      <div className="community__cards">
        {slots.map((code, i) => (
          <Card key={i} code={code} size="lg" dealDelayMs={i * 90} />
        ))}
      </div>
      {totalPot > 0 && (
        <div className="community__pot">
          <PotSeal amount={totalPot} label="底池" size="md" pulseKey={totalPot} />
        </div>
      )}
    </div>
  );
}
