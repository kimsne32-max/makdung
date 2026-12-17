#!/usr/bin/env python3
"""Fetch latest KRX stock quotes (Yahoo Finance) & Korean news (Google News RSS) into quotes.json."""
import datetime
import json
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; WarrenMakdungBot/1.0)"}


def fetch_json(url: str) -> dict:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_yahoo_kr(ticker: str, exchange_hint: str = ""):
    suffixes = [".KQ", ".KS"] if "KOSDAQ" in exchange_hint.upper() else [".KS", ".KQ"]
    for suffix in suffixes:
        sym = f"{ticker}{suffix}"
        try:
            intra_url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=1d&interval=5m"
            daily_url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=1mo&interval=1d"
            intra = fetch_json(intra_url)["chart"]["result"][0]
            daily = fetch_json(daily_url)["chart"]["result"][0]
            meta = intra["meta"]
            price = meta.get("regularMarketPrice")
            prev = meta.get("chartPreviousClose") or meta.get("previousClose")
            if not price:
                continue

            ts_i = intra.get("timestamp", [])
            cl_i = intra["indicators"]["quote"][0].get("close", [])
            intraday = []
            for t, c in zip(ts_i, cl_i):
                if c is not None:
                    dt = datetime.datetime.fromtimestamp(t, tz=KST)
                    intraday.append([dt.strftime("%H:%M"), round(c)])

            ts_d = daily.get("timestamp", [])
            cl_d = daily["indicators"]["quote"][0].get("close", [])
            daily_pts = []
            for t, c in zip(ts_d, cl_d):
                if c is not None:
                    dt = datetime.datetime.fromtimestamp(t, tz=KST)
                    daily_pts.append([dt.strftime("%m/%d"), round(c)])

            chg = round(price - prev) if prev else 0
            chg_pct = round((chg / prev) * 100, 2) if prev else 0.0
            q0 = intra["indicators"]["quote"][0]
            highs = [x for x in q0.get("high", []) if x is not None]
            lows = [x for x in q0.get("low", []) if x is not None]
            opens = [x for x in q0.get("open", []) if x is not None]
            vols = [x for x in q0.get("volume", []) if x is not None]

            return {
                "price": round(price),
                "prevClose": round(prev) if prev else round(price),
                "change": chg,
                "changePct": chg_pct,
                "open": round(opens[0]) if opens else round(price),
                "high": round(max(highs)) if highs else round(price),
                "low": round(min(lows)) if lows else round(price),
                "volume": int(sum(vols)) if vols else int(meta.get("regularMarketVolume") or 0),
                "exchange": "KOSDAQ" if suffix == ".KQ" else "KOSPI",
                "intraday": intraday[-60:],
                "daily": daily_pts[-15:],
            }
        except Exception:
            continue
    return None


def fetch_news_kr(query: str, limit: int = 5):
    q = urllib.parse.quote(f"{query} 주식")
    url = f"https://news.google.com/rss/search?q={q}&hl=ko&gl=KR&ceid=KR:ko"
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=15) as resp:
            xml_data = resp.read()
        root = ET.fromstring(xml_data)
        items = []
        for item in root.findall("./channel/item")[:limit]:
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            pub = (item.findtext("pubDate") or "").strip()
            source_el = item.find("source")
            publisher = source_el.text.strip() if source_el is not None and source_el.text else "뉴스"
            if " - " in title:
                title = title.rsplit(" - ", 1)[0].strip()
            date_str = ""
            if pub:
                try:
                    dt = datetime.datetime.strptime(pub[:25], "%a, %d %b %Y %H:%M:%S")
                    date_str = dt.strftime("%m.%d")
                except Exception:
                    date_str = pub[:10]
            items.append({
                "date": date_str,
                "publisher": publisher,
                "title": title,
                "url": link,
            })
        return items
    except Exception:
        return []


def build_headline(out_quotes: dict) -> str:
    if not out_quotes:
        return "아직 불러온 종목 시세가 없어. watchlist.json을 확인해 줘."
    items = list(out_quotes.values())
    top = max(items, key=lambda x: abs(x.get("changePct") or 0))
    name = (top.get("name") or top.get("ticker") or "관심 종목").split(" (")[0]
    pct = top.get("changePct") or 0
    price = top.get("price")
    price_txt = f"{price:,}원" if isinstance(price, (int, float)) else ""
    headlines = top.get("headlines") or []
    top_news = headlines[0]["title"] if headlines else ""

    if pct > 0:
        move_line = f"{name}이(가) {price_txt}으로 +{pct:.2f}% 올랐어."
    elif pct < 0:
        move_line = f"{name}이(가) {price_txt}으로 {pct:.2f}% 내렸어."
    else:
        move_line = f"{name}이(가) {price_txt}으로 보합권이야."

    if top_news:
        short_news = top_news if len(top_news) <= 46 else top_news[:45].rstrip() + "…"
        return f"{move_line} 최근 소식은 '{short_news}' 참고해."
    return f"{move_line} 카드 눌러서 차트랑 공시도 같이 확인해."


def main():
    with open("watchlist.json", "r", encoding="utf-8") as f:
        watchlist = json.load(f)

    try:
        with open("quotes.json", "r", encoding="utf-8") as f:
            prev_data = json.load(f)
    except Exception:
        prev_data = {"quotes": {}}

    now_kst = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M KST")
    out_quotes = {}

    for item in watchlist:
        ticker = str(item["ticker"]).strip()
        name = item["name"]
        ex_hint = item.get("exchange", "")
        prev_entry = prev_data.get("quotes", {}).get(ticker, {})

        q_data = fetch_yahoo_kr(ticker, ex_hint) or prev_entry
        headlines = fetch_news_kr(f"{name} {ticker}") or prev_entry.get("headlines", [])

        if q_data:
            merged = dict(prev_entry)
            merged.update(q_data)
            merged["ticker"] = ticker
            merged["name"] = merged.get("name") or name
            merged["sector"] = item.get("sector") or merged.get("sector", "기타")
            merged["updatedAt"] = now_kst
            merged["headlines"] = headlines
            out_quotes[ticker] = merged

    headline = build_headline(out_quotes)
    result = {
        "generatedAt": now_kst,
        "headline": headline,
        "quotes": out_quotes,
    }
    with open("quotes.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"Updated {len(out_quotes)} stocks at {now_kst}")


if __name__ == "__main__":
    main()