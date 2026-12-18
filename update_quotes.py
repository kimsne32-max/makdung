#!/usr/bin/env python3
"""Fetch latest KRX/US stock quotes, market indices, classified news, and discover candidates into quotes.json."""
import datetime
import json
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; WarrenMakdungBot/1.0)"}

GOOD_WORDS = [
    "상승", "급등", "호실적", "흑자", "수주", "계약", "성장", "확대", "신고가",
    "최고", "돌파", "증가", "호재", "기대", "반등", "개선", "승인", "출시", "강세",
    "목표가 상향", "배당 확대", "자사주", "매입",
]
BAD_WORDS = [
    "하락", "급락", "적자", "감소", "유상증자", "전환사채", "소송", "리콜",
    "부진", "위기", "우려", "하향", "악화", "손실", "약세", "쇼크", "과징금",
    "해킹", "중단", "지연", "철회", "저점",
]

DISCOVER_POOL = [
    {"t": "005930", "n": "삼성전자", "m": "KR", "s": "반도체·AI", "what": "메모리 반도체·스마트폰·가전 글로벌 대표 기업", "r": 1},
    {"t": "000660", "n": "SK하이닉스", "m": "KR", "s": "반도체·AI", "what": "HBM 등 AI용 메모리 반도체 주력 기업", "r": 2},
    {"t": "035420", "n": "NAVER", "m": "KR", "s": "플랫폼·인터넷", "what": "검색·쇼핑·웹툰·AI 국내 대표 플랫폼", "r": 2},
    {"t": "035760", "n": "CJ ENM", "m": "KR", "s": "미디어·엔터", "what": "방송·영화·음악·커머스 종합 콘텐츠 기업", "r": 2},
    {"t": "035900", "n": "JYP Ent.", "m": "KR", "s": "미디어·엔터", "what": "글로벌 K-팝 아티스트 기획·제작사", "r": 2},
    {"t": "041510", "n": "에스엠", "m": "KR", "s": "미디어·엔터", "what": "K-팝 음반·공연·IP 사업 중심 엔터사", "r": 2},
    {"t": "012450", "n": "한화에어로스페이스", "m": "KR", "s": "우주항공", "what": "항공엔진·방산·우주발사체 핵심 기업", "r": 2},
    {"t": "006400", "n": "삼성SDI", "m": "KR", "s": "2차전지", "what": "전기차·ESS용 배터리 셀 제조사", "r": 2},
    {"t": "005380", "n": "현대차", "m": "KR", "s": "자동차", "what": "글로벌 완성차·전기차·하이브리드 제조사", "r": 1},
    {"t": "068270", "n": "셀트리온", "m": "KR", "s": "바이오", "what": "바이오시밀러·신약 개발 제약사", "r": 2},
    {"t": "105560", "n": "KB금융", "m": "KR", "s": "금융·배당", "what": "국내 대표 금융지주·배당 관심주", "r": 1},
    {"t": "AAPL", "n": "애플", "m": "US", "s": "빅테크", "what": "아이폰·맥·서비스 생태계 글로벌 기업", "r": 1},
    {"t": "NVDA", "n": "엔비디아", "m": "US", "s": "반도체·AI", "what": "AI 데이터센터용 GPU 설계 선두 기업", "r": 2},
    {"t": "MSFT", "n": "마이크로소프트", "m": "US", "s": "빅테크", "what": "클라우드(Azure)·오피스·AI 소프트웨어 기업", "r": 1},
    {"t": "DIS", "n": "디즈니", "m": "US", "s": "통신·미디어", "what": "영화·디즈니+·테마파크 글로벌 미디어 기업", "r": 2},
    {"t": "NFLX", "n": "넷플릭스", "m": "US", "s": "통신·미디어", "what": "글로벌 OTT 스트리밍 선두 기업", "r": 2},
    {"t": "GOOGL", "n": "알파벳", "m": "US", "s": "빅테크", "what": "구글 검색·유튜브·클라우드·AI 모회사", "r": 1},
]

MARKET_SYMBOLS = [
    ("kr", "국내 증시 · 환율", [("^KS11", "코스피", "pt"), ("^KQ11", "코스닥", "pt"), ("KRW=X", "원/달러", "원")]),
    ("us", "미국 증시", [("^IXIC", "나스닥", "pt"), ("^GSPC", "S&P 500", "pt")]),
]


def fetch_json(url: str) -> dict:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def classify_tone(title: str):
    if not title:
        return "neutral", "최신 뉴스 헤드라인이야."
    g = sum(1 for w in GOOD_WORDS if w in title)
    b = sum(1 for w in BAD_WORDS if w in title)
    if g > 0 and b == 0:
        return "good", "긍정적인 키워드가 포함된 소식이야. 숫자·공시도 같이 확인해."
    if b > 0 and g == 0:
        return "bad", "주의가 필요한 키워드가 있어. 원문에서 실제 영향 범위를 체크해."
    if g > 0 and b > 0:
        return "mixed", "긍정·주의 신호가 섞여 있어. 제목만 보지 말고 본문을 꼭 읽어봐."
    return "neutral", "중립적인 최신 헤드라인이야. 흐름 파악용으로 가볍게 참고해."


def fetch_yahoo_symbol(sym: str, is_kr: bool = False):
    intra_url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?range=1d&interval=5m"
    daily_url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?range=1mo&interval=1d"
    intra = fetch_json(intra_url)["chart"]["result"][0]
    daily = fetch_json(daily_url)["chart"]["result"][0]
    meta = intra["meta"]
    price = meta.get("regularMarketPrice")
    prev = meta.get("chartPreviousClose") or meta.get("previousClose")
    if not price:
        return None

    def fmt_num(v):
        return round(v) if is_kr else round(float(v), 2)

    ts_i = intra.get("timestamp", [])
    cl_i = intra["indicators"]["quote"][0].get("close", [])
    intraday = []
    for t, c in zip(ts_i, cl_i):
        if c is not None:
            dt = datetime.datetime.fromtimestamp(t, tz=KST)
            intraday.append([dt.strftime("%H:%M"), fmt_num(c)])

    ts_d = daily.get("timestamp", [])
    cl_d = daily["indicators"]["quote"][0].get("close", [])
    daily_pts = []
    for t, c in zip(ts_d, cl_d):
        if c is not None:
            dt = datetime.datetime.fromtimestamp(t, tz=KST)
            daily_pts.append([dt.strftime("%m/%d"), fmt_num(c)])

    chg = fmt_num(price - prev) if prev else 0
    chg_pct = round(((price - prev) / prev) * 100, 2) if prev else 0.0
    q0 = intra["indicators"]["quote"][0]
    highs = [x for x in q0.get("high", []) if x is not None]
    lows = [x for x in q0.get("low", []) if x is not None]
    opens = [x for x in q0.get("open", []) if x is not None]
    vols = [x for x in q0.get("volume", []) if x is not None]

    return {
        "price": fmt_num(price),
        "prevClose": fmt_num(prev) if prev else fmt_num(price),
        "change": chg,
        "changePct": chg_pct,
        "open": fmt_num(opens[0]) if opens else fmt_num(price),
        "high": fmt_num(max(highs)) if highs else fmt_num(price),
        "low": fmt_num(min(lows)) if lows else fmt_num(price),
        "volume": int(sum(vols)) if vols else int(meta.get("regularMarketVolume") or 0),
        "currency": "KRW" if is_kr else "USD",
        "intraday": intraday[-60:],
        "daily": daily_pts[-15:],
    }


def fetch_yahoo_kr(ticker: str, exchange_hint: str = ""):
    suffixes = [".KQ", ".KS"] if "KOSDAQ" in exchange_hint.upper() else [".KS", ".KQ"]
    for suffix in suffixes:
        try:
            data = fetch_yahoo_symbol(f"{ticker}{suffix}", is_kr=True)
            if data:
                data["exchange"] = "KOSDAQ" if suffix == ".KQ" else "KOSPI"
                return data
        except Exception:
            continue
    return None


def fetch_yahoo_us(ticker: str):
    try:
        data = fetch_yahoo_symbol(ticker, is_kr=False)
        if data:
            data["exchange"] = "US"
            return data
    except Exception:
        pass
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
            tone, reading = classify_tone(title)
            items.append({
                "date": date_str,
                "publisher": publisher,
                "title": title,
                "url": link,
                "tone": tone,
                "reading": reading,
            })
        return items
    except Exception:
        return []


def fetch_markets(now_kst: str):
    markets = []
    for _key, title, defs in MARKET_SYMBOLS:
        facts = []
        pcts = []
        for sym, label, unit in defs:
            try:
                d = fetch_yahoo_symbol(sym, is_kr=False)
                if not d:
                    continue
                p = d["price"]
                pct = d["changePct"]
                pcts.append((label, pct))
                sign = "+" if pct > 0 else ""
                p_str = f"{p:,.2f}"
                facts.append(f"{label}: {p_str}{unit} ({sign}{pct:.2f}%)")
            except Exception:
                continue
        if not facts:
            continue
        up_cnt = sum(1 for _, pct in pcts if pct > 0)
        down_cnt = sum(1 for _, pct in pcts if pct < 0)
        if up_cnt > down_cnt:
            reading = "전반적으로 상승 우위 흐름이야. 변동성 큰 종목은 추격 매수 전에 이유부터 확인해."
        elif down_cnt > up_cnt:
            reading = "전반적으로 약세 흐름이야. 관심 종목이 시장 때문인지 개별 악재 때문인지 구분해서 봐."
        else:
            reading = "혼조세 흐름이야. 지수보다 개별 종목 뉴스랑 거래량을 같이 체크해."
        markets.append({
            "title": title,
            "asOf": now_kst,
            "facts": facts,
            "reading": reading,
            "sources": [{"publisher": "Yahoo Finance", "title": title, "url": "https://finance.yahoo.com", "date": now_kst[:10]}],
        })
    return markets


def build_discover(now_kst: str, prev_discover: list, prev_cand_news: dict):
    prev_map = {x.get("t"): x for x in (prev_discover or []) if x.get("t")}
    discover = []
    cand_news = dict(prev_cand_news or {})

    for item in DISCOVER_POOL:
        t = item["t"]
        is_kr = item["m"] == "KR"
        q = fetch_yahoo_kr(t) if is_kr else fetch_yahoo_us(t)
        prev_item = prev_map.get(t, {})
        price = q["price"] if q else prev_item.get("price")
        pct = q["changePct"] if q else prev_item.get("changePct")

        news = fetch_news_kr(f"{item['n']} {t}", limit=1)
        top_n = news[0] if news else None
        if top_n:
            cand_news[t] = {
                "date": top_n["date"],
                "publisher": top_n["publisher"],
                "title": top_n["title"],
                "url": top_n["url"],
                "tone": top_n["tone"],
                "fact": top_n["title"],
            }

        if price is None:
            continue

        entry = {
            "t": t,
            "n": item["n"],
            "m": item["m"],
            "s": item["s"],
            "r": item["r"],
            "what": item["what"],
            "price": price,
            "currency": "KRW" if is_kr else "USD",
            "changePct": pct if pct is not None else 0.0,
            "updatedAt": now_kst,
        }
        if top_n:
            entry["newsTitle"] = top_n["title"]
            entry["newsUrl"] = top_n["url"]
            entry["newsDate"] = top_n["date"]
            entry["newsPublisher"] = top_n["publisher"]
            entry["tone"] = top_n["tone"]
        elif prev_item.get("newsTitle"):
            for k in ("newsTitle", "newsUrl", "newsDate", "newsPublisher", "tone"):
                if k in prev_item:
                    entry[k] = prev_item[k]
        discover.append(entry)

    discover.sort(key=lambda x: abs(x.get("changePct") or 0), reverse=True)
    return discover, cand_news


def build_headline(out_quotes: dict, markets: list) -> str:
    if not out_quotes:
        return "아직 불러온 종목 시세가 없어. watchlist.json을 확인해 줘."
    items = list(out_quotes.values())
    top = max(items, key=lambda x: abs(x.get("changePct") or 0))
    name = (top.get("name") or top.get("ticker") or "관심 종목").split(" (")[0]
    pct = top.get("changePct") or 0
    price = top.get("price")
    cur = top.get("currency", "KRW")
    if isinstance(price, (int, float)):
        price_txt = f"{price:,}원" if cur == "KRW" else f"${price:,.2f}"
    else:
        price_txt = ""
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
        market = item.get("market", "US" if ticker.isalpha() else "KR")
        prev_entry = prev_data.get("quotes", {}).get(ticker, {})

        q_data = (fetch_yahoo_us(ticker) if market == "US" else fetch_yahoo_kr(ticker, ex_hint)) or prev_entry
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

    markets = fetch_markets(now_kst) or prev_data.get("markets", [])
    discover, cand_news = build_discover(now_kst, prev_data.get("discover", []), prev_data.get("candNews", {}))
    headline = build_headline(out_quotes, markets)
    headline_note = f"관심 {len(out_quotes)}개 · 시장 지수 {len(markets)}개 · 관찰 후보 {len(discover)}개를 {now_kst} 기준으로 새로 갱신했어."

    result = {
        "generatedAt": now_kst,
        "headline": headline,
        "headlineNote": headline_note,
        "markets": markets,
        "quotes": out_quotes,
        "candNews": cand_news,
        "discover": discover,
    }
    with open("quotes.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"Updated {len(out_quotes)} watchlist, {len(markets)} markets, {len(discover)} discover at {now_kst}")


if __name__ == "__main__":
    main()
