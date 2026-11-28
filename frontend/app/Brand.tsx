import { Landmark } from "lucide-react";

export default function Brand() {
  return (
    <span className="brand">
      <span className="brandmark" aria-hidden="true">
        <Landmark size={23} strokeWidth={1.8} />
      </span>
      JanSetu
    </span>
  );
}
