"""Alpha Vantage client with persistent TTL cache and a process-safe request budget."""
import json
import math
import os
import re
import sqlite3
from contextlib import contextmanager
import time
from datetime import datetime, timezone
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.getenv("FINNIE_DATA_DIR", str(ROOT / ".data")))

class MarketUnavailable(Exception):
    pass

def utc_now():
    return datetime.now(timezone.utc).isoformat()

def validate_symbol(symbol: str) -> str:
    symbol = symbol.strip().upper()
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9.:-]{0,19}", symbol):
        raise ValueError("Enter a valid ticker of up to 20 characters.")
    return symbol

class MarketDataService:
    def __init__(self, db_path=None, client=None, clock=time.time):
        self.db_path = Path(db_path) if db_path else DATA_DIR / "market.sqlite3"
        self.client = client
        self.clock = clock
        self.ttl = 900
        self.max_stale = 7 * 86400

    @contextmanager
    def _db(self):
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.db_path, timeout=10)
        try:
            db.execute("CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, body TEXT, fetched REAL)")
            db.execute("CREATE TABLE IF NOT EXISTS requests (sent REAL NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS cooldown (id INTEGER PRIMARY KEY, until REAL NOT NULL)")
            with db:
                yield db
        finally:
            db.close()

    def _fetch(self, function: str, symbol: str):
        key = function + ":" + symbol
        now = self.clock()
        with self._db() as db:
            row = db.execute("SELECT body, fetched FROM cache WHERE key=?", (key,)).fetchone()
        if row and now - row[1] < self.ttl:
            return self._envelope(row, "cached")
        try:
            api_key = os.getenv("ALPHA_VANTAGE_API_KEY", "")
            if not api_key:
                raise MarketUnavailable("Set ALPHA_VANTAGE_API_KEY to enable market data.")
            # Reserve a request transactionally across workers; avoid unbounded retries on quota.
            with self._db() as db:
                db.execute("BEGIN IMMEDIATE")
                db.execute("DELETE FROM requests WHERE sent < ?", (now - 86400,))
                recent = db.execute("SELECT COUNT(*) FROM requests WHERE sent > ?", (now - 60,)).fetchone()[0]
                daily = db.execute("SELECT COUNT(*) FROM requests").fetchone()[0]
                cooldown = db.execute("SELECT until FROM cooldown WHERE id=1").fetchone()
                budget = max(1, int(os.getenv("ALPHA_VANTAGE_DAILY_BUDGET", "25")))
                if (cooldown and cooldown[0] > now) or recent >= 5 or daily >= budget:
                    raise MarketUnavailable("Market request budget reached; try later or use cached data.")
                db.execute("INSERT INTO requests(sent) VALUES (?)", (now,))
            params = {"function": function, "symbol" if function != "NEWS_SENTIMENT" else "tickers": symbol,
                      "apikey": api_key}
            if function == "NEWS_SENTIMENT":
                params["limit"] = "10"
            if self.client is None:
                with httpx.Client(timeout=12) as client:
                    response = client.get("https://www.alphavantage.co/query", params=params)
            else:
                response = self.client.get("https://www.alphavantage.co/query", params=params)
            if response.status_code == 429:
                self._cooldown(now)
                raise MarketUnavailable("Provider rate limit reached.")
            if response.status_code >= 400:
                raise MarketUnavailable("Market provider is temporarily unavailable.")
            body = response.json()
            if not isinstance(body, dict):
                raise MarketUnavailable("Market provider returned an invalid response.")
            if any(key in body for key in ("Note", "Information")):
                self._cooldown(now)
                raise MarketUnavailable("Provider quota or endpoint entitlement prevents this request.")
            if "Error Message" in body:
                raise MarketUnavailable("Provider could not find data for this symbol.")
            self._validate_body(function, body)
            with self._db() as db:
                db.execute("INSERT OR REPLACE INTO cache VALUES (?, ?, ?)", (key, json.dumps(body), now))
            return self._envelope((json.dumps(body), now), "fetched")
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError, MarketUnavailable) as error:
            message = str(error) if isinstance(error, MarketUnavailable) else "Market provider returned unavailable or invalid data."
            if row and now - row[1] <= self.max_stale:
                result = self._envelope(row, "stale")
                result["warning"] = message
                return result
            raise MarketUnavailable(message) from None

    def _cooldown(self, now):
        with self._db() as db:
            db.execute("INSERT OR REPLACE INTO cooldown VALUES (1, ?)", (now + 60,))

    @staticmethod
    def _validate_body(function, body):
        if function == "GLOBAL_QUOTE":
            quote = body.get("Global Quote", {})
            if not isinstance(quote, dict):
                raise MarketUnavailable("Provider returned an invalid quote.")
            if not quote.get("05. price") or not quote.get("07. latest trading day"):
                raise MarketUnavailable("No quote is available for this symbol.")
            datetime.strptime(quote["07. latest trading day"], "%Y-%m-%d")
            numbers = [float(str(quote.get(key, "nan")).rstrip("%")) for key in ("05. price", "09. change", "10. change percent")]
            if not all(math.isfinite(n) for n in numbers) or numbers[0] <= 0:
                raise MarketUnavailable("Provider returned invalid quote numbers.")
        elif function == "TIME_SERIES_DAILY":
            series = body.get("Time Series (Daily)")
            if not isinstance(series, dict) or not series:
                raise MarketUnavailable("Daily history is unavailable for this symbol.")
            for day, values in series.items():
                datetime.strptime(day, "%Y-%m-%d")
                value = float(values["4. close"])
                if not math.isfinite(value) or value <= 0:
                    raise MarketUnavailable("Provider returned invalid history.")
        elif not isinstance(body.get("feed"), list):
            raise MarketUnavailable("News is unavailable for this symbol.")

    @staticmethod
    def _envelope(row, status):
        return {"payload": json.loads(row[0]), "cache_status": status, "stale": status == "stale",
                "fetched_at": datetime.fromtimestamp(row[1], timezone.utc).isoformat(),
                "provider": "Alpha Vantage", "warning": None}

    def quote(self, symbol):
        symbol = validate_symbol(symbol)
        result = self._fetch("GLOBAL_QUOTE", symbol)
        quote = result.pop("payload")["Global Quote"]
        result.update(symbol=symbol, price=float(quote["05. price"]),
                      change=float(quote["09. change"]), change_percent=float(str(quote["10. change percent"]).rstrip("%")),
                      data_as_of=quote["07. latest trading day"],
                      price_note="Provider quote; may be end-of-day or delayed depending on your plan. Currency is not supplied by this endpoint.")
        return result

    def history(self, symbol):
        symbol = validate_symbol(symbol)
        result = self._fetch("TIME_SERIES_DAILY", symbol)
        series = result.pop("payload")["Time Series (Daily)"]
        points = []
        for day, values in sorted(series.items()):
            price = float(values["4. close"])
            if not math.isfinite(price) or price <= 0:
                raise MarketUnavailable("Provider returned invalid history.")
            points.append({"date": day, "close": price})
        result.update(symbol=symbol, points=points[-100:], data_as_of=points[-1]["date"])
        return result

    def news(self, symbol):
        symbol = validate_symbol(symbol)
        result = self._fetch("NEWS_SENTIMENT", symbol)
        body = result.pop("payload")
        articles = []
        for article in body["feed"][:10]:
            if not isinstance(article, dict):
                continue
            url = str(article.get("url", ""))
            if not url.startswith("https://"):
                continue
            articles.append({"title": str(article.get("title", ""))[:500], "url": url,
                             "publisher": str(article.get("source", ""))[:120],
                             "published_at": str(article.get("time_published", ""))[:32],
                             "summary": str(article.get("summary", ""))[:1600]})
        result.update(symbol=symbol, articles=articles, data_as_of=max((a["published_at"] for a in articles), default=None))
        return result

market_data = MarketDataService()
