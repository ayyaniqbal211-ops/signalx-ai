# SignalX AI — independent signal platform MVP

This is a starter project for a website dashboard plus Telegram signal delivery.
It does **not** scrape Quotex/Pocket Option, bypass broker controls, or claim
profitable predictions. It is independent of any broker.

## Important market-data limitation
The app can accept ticks for `FOREX` and `OTC`, but an OTC label does not create
an OTC price feed. OTC prices are often broker-specific synthetic prices.
Connect only a feed you are authorized to use for the exact instruments you
intend to analyze. Do not mix demo and live data.

## Run locally
1. Install Python 3.11+.
2. Create a virtual environment and install dependencies:
   `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and configure Telegram credentials.
4. Start:
   `uvicorn app.main:app --reload`
5. Open `http://127.0.0.1:8000`.

## Telegram setup
1. Create a bot through Telegram's official `@BotFather`.
2. Put its token in `TELEGRAM_BOT_TOKEN`.
3. Obtain your destination chat ID and put it in `TELEGRAM_CHAT_ID`.
4. Start a conversation with the bot before sending it messages.

## Selectable pair watchlist
The dashboard starts with the following 10 pairs enabled:
- EUR/USD (Forex), GBP/USD (Forex), USD/JPY (Forex)
- AUD/USD (Forex), USD/CAD (Forex), GBP/JPY (Forex), EUR/JPY (Forex)
- EUR/USD (OTC), GBP/USD (OTC), USD/JPY (OTC)

Use the dashboard checkboxes and **Save selected pairs** to change the active
watchlist. The backend rejects incoming ticks for pairs that are not enabled.
`GET /api/pairs` returns the current configuration; `POST /api/pairs` updates it.

## Feed integration
POST JSON ticks to `/api/tick`:
```json
{"symbol":"EURUSD","market":"FOREX","price":1.08425}
```
For OTC:
```json
{"symbol":"EURUSD-OTC","market":"OTC","price":1.08425}
```
If `FEED_API_KEY` is set, send it as the `X-Feed-Key` header.

The engine needs at least 20 ticks per instrument before it can emit a signal.
It uses a transparent short-term moving-average/momentum heuristic and selects
an expiry from 5, 10, 15, 20, 25 or 30 seconds based on its heuristic score.
This selection is a prototype rule, not evidence that any expiry is profitable.

## Before any real-money use
- Add persistent storage, authentication, rate limits, TLS, audit logs and monitoring.
- Add a provider-specific feed adapter and verify timestamps, gaps, spread and
  symbol mapping.
- Backtest on time-aligned historical data and run forward paper tests.
- Report sample size and confidence intervals; do not market a small sample as
  an accuracy guarantee.
- Add per-instrument strategy calibration and configurable expiry rules.
