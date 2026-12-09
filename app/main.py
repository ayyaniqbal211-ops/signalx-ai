import os
from datetime import datetime, timezone
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import httpx
from dotenv import load_dotenv
from app.engine import SignalEngine, Tick

load_dotenv()
app = FastAPI(title="SignalX AI", description="Independent market signal dashboard")
app.mount("/static", StaticFiles(directory="app/static"), name="static")
engine = SignalEngine(float(os.getenv("MIN_CONFIDENCE", "0.65")))

DEFAULT_PAIRS = [
    {"symbol": "EUR/USD", "market": "FOREX", "enabled": True},
    {"symbol": "GBP/USD", "market": "FOREX", "enabled": True},
    {"symbol": "EUR/USD", "market": "OTC", "enabled": True},
    {"symbol": "USD/JPY", "market": "OTC", "enabled": True},
    {"symbol": "GBP/USD", "market": "OTC", "enabled": True},
    {"symbol": "GBP/JPY", "market": "FOREX", "enabled": True},
    {"symbol": "EUR/JPY", "market": "FOREX", "enabled": True},
    {"symbol": "USD/CAD", "market": "FOREX", "enabled": True},
    {"symbol": "AUD/USD", "market": "FOREX", "enabled": True},
    {"symbol": "USD/JPY", "market": "FOREX", "enabled": True},
]
selected_pairs = {(p["symbol"], p["market"]) for p in DEFAULT_PAIRS}

class PairConfig(BaseModel):
    pairs: list[dict]

class TickIn(BaseModel):
    symbol: str = Field(min_length=3, max_length=20)
    market: str = Field(pattern="^(FOREX|OTC)$")
    price: float = Field(gt=0)
    timestamp: datetime | None = None

@app.get("/", response_class=HTMLResponse)
def home():
    with open("app/static/index.html", encoding="utf-8") as f:
        return f.read()

@app.get("/api/pairs")
def get_pairs():
    return {"pairs": [
        {**p, "enabled": (p["symbol"], p["market"]) in selected_pairs}
        for p in DEFAULT_PAIRS
    ]}

@app.post("/api/pairs")
def set_pairs(config: PairConfig):
    global selected_pairs
    allowed = {(p["symbol"], p["market"]) for p in DEFAULT_PAIRS}
    chosen = set()
    for item in config.pairs:
        key = (str(item.get("symbol", "")).upper(), str(item.get("market", "")).upper())
        if key not in allowed:
            raise HTTPException(status_code=400, detail=f"Pair not in supported watchlist: {key}")
        chosen.add(key)
    selected_pairs = chosen
    return get_pairs()

@app.get("/api/status")
def status():
    return {"service": "SignalX AI", "feed_status": "WAITING_FOR_AUTHENTICATED_FEED",
            **engine.snapshot()}

async def telegram_send(message: str):
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        return False
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.post(url, json={"chat_id": chat_id, "text": message})
        r.raise_for_status()
    return True

@app.post("/api/tick")
async def ingest_tick(data: TickIn, x_feed_key: str | None = Header(default=None)):
    expected = os.getenv("FEED_API_KEY")
    if expected and x_feed_key != expected:
        raise HTTPException(status_code=401, detail="Invalid feed API key")
    pair_key = (data.symbol.upper(), data.market.upper())
    if pair_key not in selected_pairs:
        raise HTTPException(status_code=403, detail="This pair is not enabled in your watchlist")
    ts = data.timestamp or datetime.now(timezone.utc)
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    signal = engine.add_tick(Tick(data.symbol.upper(), data.price, ts, data.market))
    if signal:
        msg = (f"SignalX {signal['market']} | {signal['symbol']}\\n"
               f"{signal['direction']} | expiry {signal['expiry_seconds']}s\\n"
               f"Entry: {signal['entry']}\\n"
               f"Heuristic score: {signal['confidence']} (not a win probability)\\n"
               "Educational estimate; verify your own feed and risk.")
        try:
            await telegram_send(msg)
        except Exception:
            # Keep signal available on website even if Telegram is temporarily down.
            pass
    return {"accepted": True, "signal": signal}

@app.get("/health")
def health():
    return {"ok": True}
