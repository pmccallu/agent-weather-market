#!/usr/bin/env python3
"""Fetch 36-hour forecast for Los Angeles, CA and email it in Celsius.

Requires env var: GMAIL_APP_PASSWORD
"""

import os
import smtplib
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import httpx

LATITUDE = 34.0522
LONGITUDE = -118.2437

SENDER = "your-gmail@gmail.com"
RECIPIENTS = ["recipient@example.com"]

GREETING = "Доброго ранку! Нехай сьогоднішній день принесе тобі лише радість і щастя!"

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


def fetch_forecast() -> dict:
    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={LATITUDE}&longitude={LONGITUDE}"
        "&hourly=temperature_2m,apparent_temperature,weathercode"
        ",precipitation_probability,windspeed_10m"
        "&daily=temperature_2m_max,temperature_2m_min,weathercode"
        ",precipitation_sum,windspeed_10m_max"
        "&forecast_days=2"
        "&temperature_unit=celsius"
        "&windspeed_unit=kmh"
        "&precipitation_unit=mm"
        "&timezone=America%2FLos_Angeles"
    )
    resp = httpx.get(url, timeout=10)
    resp.raise_for_status()
    return resp.json()


def _hourly_rows(hourly: dict, date_str: str, hourly_limit: int) -> str:
    rows = []
    count = 0
    for i, t in enumerate(hourly["time"]):
        if count >= hourly_limit:
            break
        if not t.startswith(date_str):
            continue
        dt = datetime.fromisoformat(t)
        cond = WMO.get(hourly["weathercode"][i], f"Code {hourly['weathercode'][i]}")
        rows.append(
            f"<tr>"
            f"<td>{dt.strftime('%I:%M %p')}</td>"
            f"<td>{hourly['temperature_2m'][i]:.0f}&deg;C "
            f"<span style='color:#888'>(feels {hourly['apparent_temperature'][i]:.0f}&deg;C)</span></td>"
            f"<td>{cond}</td>"
            f"<td>{hourly['precipitation_probability'][i]}%</td>"
            f"<td>{hourly['windspeed_10m'][i]:.0f} km/h</td>"
            f"</tr>"
        )
        count += 1
    return "\n".join(rows)


def _day_block(daily: dict, hourly: dict, idx: int, label: str, hourly_limit: int) -> str:
    date_str = daily["time"][idx]
    dt = datetime.fromisoformat(date_str)
    cond = WMO.get(daily["weathercode"][idx], f"Code {daily['weathercode'][idx]}")
    lo = daily["temperature_2m_min"][idx]
    hi = daily["temperature_2m_max"][idx]
    precip = daily["precipitation_sum"][idx]
    wind = daily["windspeed_10m_max"][idx]

    return f"""
<h2 style="margin-bottom:4px;color:#5c3a1a">{label} &mdash; {dt.strftime('%A, %B %d')}</h2>
<p style="margin-top:4px">
  <strong>{cond}</strong> &bull;
  {lo:.0f}&ndash;{hi:.0f}&deg;C &bull;
  {precip:.1f}mm precip &bull;
  winds up to {wind:.0f}&nbsp;km/h
</p>
<table style="border-collapse:collapse;font-size:13px;width:100%">
  <thead>
    <tr style="background:#f5e8dc;text-align:left">
      <th style="padding:4px 8px">Time</th>
      <th style="padding:4px 8px">Temp</th>
      <th style="padding:4px 8px">Condition</th>
      <th style="padding:4px 8px">Precip</th>
      <th style="padding:4px 8px">Wind</th>
    </tr>
  </thead>
  <tbody style="font-family:monospace">
    {_hourly_rows(hourly, date_str, hourly_limit)}
  </tbody>
</table>
"""


def build_email(data: dict) -> tuple[str, str]:
    daily = data["daily"]
    hourly = data["hourly"]

    today_cond = WMO.get(daily["weathercode"][0], "")
    today_lo = daily["temperature_2m_min"][0]
    today_hi = daily["temperature_2m_max"][0]
    today_dt = datetime.fromisoformat(daily["time"][0])

    subject = (
        f"LA Weather \u2014 {today_dt.strftime('%a %b %d')}: "
        f"{today_cond}, {today_lo:.0f}\u2013{today_hi:.0f}\u00b0C"
    )

    # 36 hours total: 24 today + 12 tomorrow
    html = f"""<!DOCTYPE html>
<html>
<body style="font-family:Arial,sans-serif;max-width:720px;margin:auto;padding:16px">
  <p style="font-size:22px;font-weight:bold;color:#c0392b;margin-bottom:4px">{GREETING}</p>
  <h1 style="color:#5c3a1a;border-bottom:2px solid #f5e8dc;padding-bottom:8px;margin-top:4px">
    36-Hour Forecast &mdash; Los Angeles, CA
  </h1>
  <p style="color:#888;font-size:12px">
    Generated {datetime.now().strftime('%B %d, %Y at %I:%M %p PT')}
  </p>
  {_day_block(daily, hourly, 0, 'Today', 24)}
  <hr style="border:1px solid #f5e8dc;margin:20px 0">
  {_day_block(daily, hourly, 1, 'Tomorrow (first 12 hrs)', 12)}
  <p style="color:#bbb;font-size:11px;margin-top:24px">
    Weather data from <a href="https://open-meteo.com" style="color:#bbb">Open-Meteo</a>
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
    data = fetch_forecast()
    subject, html = build_email(data)
    send_email(subject, html)
