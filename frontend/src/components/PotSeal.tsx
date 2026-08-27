import "./PotSeal.css";

interface PotSealProps {
  amount: number;
  label?: string;
  size?: "sm" | "md" | "lg";
  pulseKey?: string | number;
}

/** 底池 / 数值印章：圆形火漆章造型（前端风格.md §4.2）。 */
export function PotSeal({ amount, label, size = "md", pulseKey }: PotSealProps) {
  return (
    <div className={`pot-seal pot-seal--${size}`} key={pulseKey}>
      {label && <span className="pot-seal__label">{label}</span>}
      <span className="pot-seal__amount font-numeric">{amount.toLocaleString("en-US")}</span>
    </div>
  );
}
