import json, os, requests, pandas as pd

TOKEN = os.environ["TELEGRAM_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "AVAXUSDT"]
INTERVALS = ["1h", "1d"]
PERIOD = 14
OVERBOUGHT, OVERSOLD = 70, 30
STATE_FILE = "state.json"

def rsi(closes, period=PERIOD):
    delta = closes.diff()
    gain = delta.clip(lower=0).ewm(alpha=1/period, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1/period, adjust=False).mean()
    return 100 - 100 / (1 + gain / loss)

def get_rsi(symbol, interval):
    r = requests.get(
        "https://data-api.binance.vision/api/v3/klines",
        params={"symbol": symbol, "interval": interval, "limit": 200},
        timeout=15,
    )
    r.raise_for_status()
    data = r.json()
    # Son mum henüz kapanmadı; kapanmış son muma göre hesapla
    closes = pd.Series([float(k[4]) for k in data[:-1]])
    return rsi(closes).iloc[-1], closes.iloc[-1]

def get_live_price(symbol):
    r = requests.get(
        "https://data-api.binance.vision/api/v3/ticker/price",
        params={"symbol": symbol},
        timeout=15,
    )
    r.raise_for_status()
    return float(r.json()["price"])

def notify(text):
    requests.post(
        f"https://api.telegram.org/bot{TOKEN}/sendMessage",
        data={"chat_id": CHAT_ID, "text": text},
        timeout=15,
    )

def zone(value):
    if value >= OVERBOUGHT: return "overbought"
    if value <= OVERSOLD: return "oversold"
    return "neutral"

def main():
    state = json.load(open(STATE_FILE)) if os.path.exists(STATE_FILE) else {}
    for sym in SYMBOLS:
        for interval in INTERVALS:
            key = f"{sym}|{interval}"
            try:
                value, close_price = get_rsi(sym, interval)
            except Exception as e:
                print(f"{sym} {interval} hata: {e}")
                continue
            current, previous = zone(value), state.get(key, "neutral")
            if current != previous:
                try:
                    live = get_live_price(sym)
                except Exception:
                    live = "alınamadı"
                prices = f"Anlık fiyat: {live}\nMum kapanışı ({interval}): {close_price}"
                if current == "overbought":
                    notify(f"🔴 {sym} [{interval}] aşırı alım bölgesinde\nRSI({PERIOD}): {value:.1f}\n{prices}")
                elif current == "oversold":
                    notify(f"🟢 {sym} [{interval}] aşırı satım bölgesinde\nRSI({PERIOD}): {value:.1f}\n{prices}")
                state[key] = current
            print(f"{sym} {interval}: RSI {value:.1f} ({current})")
    json.dump(state, open(STATE_FILE, "w"))

if __name__ == "__main__":
    main()
