from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from statistics import mean
import uuid

@dataclass
class Tick:
    symbol: str
    price: float
    timestamp: datetime
    market: str = "FOREX"  # FOREX or OTC

class SignalEngine:
    """Transparent rule-based baseline. Not an AI model or a profitability claim."""
    def __init__(self, min_confidence=0.65):
        self.prices = defaultdict(lambda: deque(maxlen=180))
        self.min_confidence = min_confidence
        self.open_signals = {}
        self.history = deque(maxlen=200)

    def add_tick(self, tick: Tick):
        if tick.price <= 0:
            raise ValueError("Price must be positive")
        q = self.prices[(tick.symbol, tick.market)]
        q.append(tick)
        self._settle(tick.symbol, tick.market, tick)

        # Need a meaningful sample before attempting a signal.
        if len(q) < 20:
            return None
        vals = [x.price for x in q]
        fast = mean(vals[-5:])
        slow = mean(vals[-20:])
        momentum = (vals[-1] - vals[-6]) / vals[-6]
        volatility = max((max(vals[-10:]) - min(vals[-10:])) / vals[-1], 1e-8)

        # Directional score; confidence is a heuristic, not a calibrated probability.
        trend = (fast - slow) / vals[-1]
        score = abs(trend) / volatility + abs(momentum) / volatility
        confidence = min(0.90, 0.50 + score * 0.12)
        if confidence < self.min_confidence or abs(momentum) < 0.00001:
            return None

        direction = "CALL" if trend + momentum > 0 else "PUT"
        # Select a short expiry from the strength of the signal.
        expiry = (5 if confidence < .68 else 10 if confidence < .71 else
                  15 if confidence < .74 else 20 if confidence < .77 else
                  25 if confidence < .81 else 30)
        signal = {
            "id": str(uuid.uuid4())[:8],
            "symbol": tick.symbol,
            "market": tick.market,
            "direction": direction,
            "entry": tick.price,
            "expiry_seconds": expiry,
            "created_at": tick.timestamp.isoformat(),
            "expires_at": (tick.timestamp + timedelta(seconds=expiry)).isoformat(),
            "confidence": round(confidence, 2),
            "status": "OPEN",
            "note": "Rule-based estimate; not a guarantee."
        }
        self.open_signals[signal["id"]] = signal
        return signal

    def _settle(self, symbol, market, tick):
        for sid, s in list(self.open_signals.items()):
            if s["symbol"] != symbol or s["market"] != market:
                continue
            expiry = datetime.fromisoformat(s["expires_at"])
            if tick.timestamp < expiry:
                continue
            won = (tick.price > s["entry"] and s["direction"] == "CALL") or (
                tick.price < s["entry"] and s["direction"] == "PUT")
            s.update(status="WIN" if won else "LOSS", exit=tick.price,
                     settled_at=tick.timestamp.isoformat())
            self.history.append(s.copy())
            del self.open_signals[sid]

    def snapshot(self):
        settled = list(self.history)
        wins = sum(1 for x in settled if x["status"] == "WIN")
        return {
            "open": list(self.open_signals.values()),
            "history": settled[-30:][::-1],
            "settled": len(settled),
            "wins": wins,
            "losses": len(settled) - wins,
            "observed_win_rate": round(wins / len(settled) * 100, 1) if settled else None
        }
