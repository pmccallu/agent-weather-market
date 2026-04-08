#!/usr/bin/env python3
"""Fetch 48-hour forecast for Landaff, NH 03585 + markets summary and email it.

Requires env var: GMAIL_APP_PASSWORD, ANTHROPIC_API_KEY
"""

import os
import smtplib
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import anthropic
import httpx
import yfinance as yf
from bs4 import BeautifulSoup

LATITUDE = 44.0765
LONGITUDE = -71.9314

SENDER = "your-gmail@gmail.com"
RECIPIENTS = ["recipient1@example.com", "recipient2@example.com"]

WMO = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Foggy", 48: "Icy fog",
    51: "Light drizzle", 53: "Moderate drizzle", 55: "Dense drizzle",
    56: "Light freezing drizzle", 57: "Heavy freezing drizzle",
    61: "Slight rain", 63: "Moderate rain", 65: "Heavy rain",
    66: "Light freezing rain", 67: "Heavy freezing rain",
    71: "Slight snow", 73: "Moderate snow", 75: "Heavy snow",
    77: "Snow grains",
    80: "Slight showers", 81: "Moderate showers", 82: "Violent showers",
    85: "Slight snow showers", 86: "Heavy snow showers",
    95: "Thunderstorm", 96: "Thunderstorm w/ slight hail", 99: "Thunderstorm w/ heavy hail",
}


MARKET_TICKERS = {
    "S&P 500":      "^GSPC",
    "NASDAQ":       "^IXIC",
    "Dow Jones":    "^DJI",
    "Russell 2000": "^RUT",
    "Gold":         "GC=F",
    "WTI Crude":    "CL=F",
    "Natural Gas":  "NG=F",
    "10Y Treasury": "^TNX",
}


def fetch_markets() -> list[dict]:
    results = []
    tickers = yf.Tickers(" ".join(MARKET_TICKERS.values()))
    for label, symbol in MARKET_TICKERS.items():
        try:
            info = tickers.tickers[symbol].fast_info
            price = info.last_price
            prev  = info.previous_close
            if price is None or prev is None:
                continue
            change     = price - prev
            pct_change = (change / prev) * 100
            results.append({
                "label":  label,
                "price":  price,
                "change": change,
                "pct":    pct_change,
            })
        except Exception:
            continue
    return results


def fetch_market_headlines() -> list[str]:
    headlines = []
    sources = [
        ("https://finance.yahoo.com/topic/stock-market-news/", "h3"),
        ("https://www.reuters.com/markets/", "a[data-testid='Heading']"),
    ]
    headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}
    for url, selector in sources:
        try:
            resp = httpx.get(url, headers=headers, timeout=10, follow_redirects=True)
            soup = BeautifulSoup(resp.text, "html.parser")
            tags = soup.select(selector)[:5]
            for tag in tags:
                text = tag.get_text(strip=True)
                if text and len(text) > 20:
                    headlines.append(text)
            if headlines:
                break
        except Exception:
            continue
    return headlines[:6]


def generate_market_content(markets: list[dict], headlines: list[str]) -> tuple[str, list[str]]:
    """Returns (summary_paragraph, list_of_5_bullet_strings)."""
    lines = [f"{m['label']}: {m['price']:,.2f} ({m['pct']:+.2f}%)" for m in markets]
    market_text   = "\n".join(lines)
    headline_text = "\n".join(f"- {h}" for h in headlines) if headlines else "No headlines available."

    client = anthropic.Anthropic()
    msg = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=500,
        messages=[{
            "role": "user",
            "content": (
                "You are writing a morning markets briefing email. Use the market data and headlines below.\n\n"
                "Return your response in exactly this format — nothing else:\n"
                "PARAGRAPH: <2-3 sentence conversational summary of overall market conditions>\n"
                "BULLET1: <key news item or factor affecting markets>\n"
                "BULLET2: <key news item or factor affecting markets>\n"
                "BULLET3: <key news item or factor affecting markets>\n"
                "BULLET4: <key news item or factor affecting markets>\n"
                "BULLET5: <key news item or factor affecting markets>\n\n"
                f"Market data:\n{market_text}\n\n"
                f"Recent headlines:\n{headline_text}"
            ),
        }],
    )

    text = msg.content[0].text.strip()
    paragraph = ""
    bullets = []
    for line in text.splitlines():
        if line.startswith("PARAGRAPH:"):
            paragraph = line[len("PARAGRAPH:"):].strip()
        elif line.startswith("BULLET"):
            colon = line.index(":")
            bullets.append(line[colon + 1:].strip())

    return paragraph, bullets[:5]


def fetch_forecast() -> dict:
    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={LATITUDE}&longitude={LONGITUDE}"
        "&hourly=temperature_2m,apparent_temperature,weathercode"
        ",precipitation_probability,windspeed_10m"
        "&daily=temperature_2m_max,temperature_2m_min,weathercode"
        ",precipitation_sum,windspeed_10m_max"
        "&forecast_days=2"
        "&temperature_unit=fahrenheit"
        "&windspeed_unit=mph"
        "&precipitation_unit=inch"
        "&timezone=America%2FNew_York"
    )
    resp = httpx.get(url, timeout=10)
    resp.raise_for_status()
    return resp.json()


def _hourly_rows(hourly: dict, date_str: str) -> str:
    rows = []
    for i, t in enumerate(hourly["time"]):
        if not t.startswith(date_str):
            continue
        dt = datetime.fromisoformat(t)
        cond = WMO.get(hourly["weathercode"][i], f"Code {hourly['weathercode'][i]}")
        rows.append(
            f"<tr>"
            f"<td>{dt.strftime('%I:%M %p')}</td>"
            f"<td>{hourly['temperature_2m'][i]:.0f}°F "
            f"<span style='color:#888'>(feels {hourly['apparent_temperature'][i]:.0f}°F)</span></td>"
            f"<td>{cond}</td>"
            f"<td>{hourly['precipitation_probability'][i]}%</td>"
            f"<td>{hourly['windspeed_10m'][i]:.0f} mph</td>"
            f"</tr>"
        )
    return "\n".join(rows)


def _day_block(daily: dict, hourly: dict, idx: int, label: str) -> str:
    date_str = daily["time"][idx]
    dt = datetime.fromisoformat(date_str)
    cond = WMO.get(daily["weathercode"][idx], f"Code {daily['weathercode'][idx]}")
    lo = daily["temperature_2m_min"][idx]
    hi = daily["temperature_2m_max"][idx]
    precip = daily["precipitation_sum"][idx]
    wind = daily["windspeed_10m_max"][idx]

    return f"""
<h2 style="margin-bottom:4px;color:#1a3a5c">{label} &mdash; {dt.strftime('%A, %B %d')}</h2>
<p style="margin-top:4px">
  <strong>{cond}</strong> &bull;
  {lo:.0f}&ndash;{hi:.0f}&deg;F &bull;
  {precip:.2f}&Prime; precip &bull;
  winds up to {wind:.0f}&nbsp;mph
</p>
<table style="border-collapse:collapse;font-size:13px;width:100%">
  <thead>
    <tr style="background:#dce8f5;text-align:left">
      <th style="padding:4px 8px">Time</th>
      <th style="padding:4px 8px">Temp</th>
      <th style="padding:4px 8px">Condition</th>
      <th style="padding:4px 8px">Precip</th>
      <th style="padding:4px 8px">Wind</th>
    </tr>
  </thead>
  <tbody style="font-family:monospace">
    {_hourly_rows(hourly, date_str)}
  </tbody>
</table>
"""


def _markets_section(markets: list[dict], summary: str, bullets: list[str]) -> str:
    def arrow(pct: float) -> str:
        return "&#9650;" if pct >= 0 else "&#9660;"

    def color(pct: float) -> str:
        return "#1a7a3c" if pct >= 0 else "#b00020"

    rows = "".join(
        f"<tr>"
        f"<td style='padding:4px 10px;font-weight:bold'>{m['label']}</td>"
        f"<td style='padding:4px 10px;text-align:right'>{m['price']:,.2f}</td>"
        f"<td style='padding:4px 10px;text-align:right;color:{color(m['pct'])}'>"
        f"{arrow(m['pct'])} {m['pct']:+.2f}%</td>"
        f"</tr>"
        for m in markets
    )

    bullet_items = "".join(f"<li style='margin:5px 0'>{b}</li>" for b in bullets)

    return f"""
<h2 style="color:#1a3a5c;margin-bottom:4px">Markets</h2>
<p style="font-size:14px;color:#333;line-height:1.6;margin-top:4px">{summary}</p>
<ul style="font-size:13px;color:#333;padding-left:18px;margin-top:8px;line-height:1.6">
  {bullet_items}
</ul>
<table style="border-collapse:collapse;font-size:13px;width:100%;margin-top:12px">
  <thead>
    <tr style="background:#dce8f5;text-align:left">
      <th style="padding:4px 10px">Index / Asset</th>
      <th style="padding:4px 10px;text-align:right">Last</th>
      <th style="padding:4px 10px;text-align:right">Change</th>
    </tr>
  </thead>
  <tbody>{rows}</tbody>
</table>
"""


def build_email(markets: list[dict], summary: str, bullets: list[str], data: dict) -> tuple[str, str]:
    daily = data["daily"]
    hourly = data["hourly"]

    today_cond = WMO.get(daily["weathercode"][0], "")
    today_lo = daily["temperature_2m_min"][0]
    today_hi = daily["temperature_2m_max"][0]
    today_dt = datetime.fromisoformat(daily["time"][0])

    subject = (
        f"Weather & Markets Summary \u2014 {today_dt.strftime('%a %b %d')}: "
        f"{today_cond}, {today_lo:.0f}\u2013{today_hi:.0f}\u00b0F"
    )

    html = f"""<!DOCTYPE html>
<html>
<body style="font-family:Arial,sans-serif;max-width:720px;margin:auto;padding:16px">
  <h1 style="color:#1a3a5c;border-bottom:2px solid #dce8f5;padding-bottom:8px">
    Weather &amp; Markets Summary &mdash; Landaff, NH 03585
  </h1>
  <p style="color:#888;font-size:12px">
    Generated {datetime.now().strftime('%B %d, %Y at %I:%M %p ET')}
  </p>
  {_markets_section(markets, summary, bullets)}
  <hr style="border:1px solid #dce8f5;margin:20px 0">
  <h2 style="color:#1a3a5c;margin-bottom:4px">48-Hour Forecast</h2>
  {_day_block(daily, hourly, 0, 'Today')}
  <hr style="border:1px solid #dce8f5;margin:20px 0">
  {_day_block(daily, hourly, 1, 'Tomorrow')}
  <p style="color:#bbb;font-size:11px;margin-top:24px">
    Weather: <a href="https://open-meteo.com" style="color:#bbb">Open-Meteo</a> &bull;
    Markets: Yahoo Finance
  </p>
</body>
</html>"""

    return subject, html


def send_email(subject: str, html: str) -> None:
    password = os.environ["GMAIL_APP_PASSWORD"]
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = SENDER
    msg["To"] = ", ".join(RECIPIENTS)
    msg.attach(MIMEText(html, "html"))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(SENDER, password)
        smtp.sendmail(SENDER, RECIPIENTS, msg.as_string())

    print(f"Sent: {subject}")
    print(f"  To: {', '.join(RECIPIENTS)}")


if __name__ == "__main__":
    print("Fetching markets...")
    markets  = fetch_markets()
    headlines = fetch_market_headlines()
    print("Generating market summary...")
    summary, bullets = generate_market_content(markets, headlines)
    print("Fetching forecast...")
    data = fetch_forecast()
    subject, html = build_email(markets, summary, bullets, data)
    send_email(subject, html)
