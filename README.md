# Agent Demo — Weather & Markets

A Claude-powered agent that sends daily morning emails with a 48-hour weather forecast for Landaff, NH and a 36-hour forecast for Los Angeles, CA, combined with a live markets summary (indices, commodities, AI-written briefing).

## What it does

### NH Weather & Markets (`daily_weather.py`)
- Fetches a 48-hour hourly forecast for Landaff, NH 03585 from [Open-Meteo](https://open-meteo.com)
- Pulls live market data (S&P 500, NASDAQ, Dow, Russell 2000, Gold, WTI Crude, Natural Gas, 10Y Treasury) via Yahoo Finance
- Scrapes market headlines from Yahoo Finance / Reuters
- Uses Claude (Haiku) to write a summary paragraph and 5 market-moving bullet points
- Sends a formatted HTML email every morning at 6:03am

### LA Weather (`daily_la_weather.py`)
- Fetches a 36-hour hourly forecast for Los Angeles, CA in Celsius
- Sends a formatted HTML email every morning at 6:05am

### Claude Agent (`agent.py`)
- Interactive agent with `get_weather`, `get_la_weather`, and `calculate` tools
- Uses `claude-opus-4-6` via the Anthropic beta tool runner

## Setup

### 1. Install dependencies

```bash
pip3 install anthropic httpx yfinance beautifulsoup4
```

### 2. Set environment variables

```bash
export ANTHROPIC_API_KEY="your-anthropic-api-key"
```

### 3. Configure Gmail

Enable 2-Step Verification on your Gmail account, then create an [App Password](https://myaccount.google.com/apppasswords). Store it in the macOS Keychain:

```bash
security add-generic-password -a your-gmail@gmail.com -s gmail_app_password -w "your-app-password"
```

Update `SENDER` and `RECIPIENTS` in each script.

### 4. Schedule daily emails (macOS launchd)

Edit `run_weather_email.sh` and `run_la_weather_email.sh` with your paths, then:

```bash
# Create LaunchAgent plists (see run_*.sh for reference)
launchctl load ~/Library/LaunchAgents/com.yourname.daily-weather.plist
launchctl load ~/Library/LaunchAgents/com.yourname.daily-la-weather.plist
```

### 5. Test

```bash
GMAIL_APP_PASSWORD=$(security find-generic-password -a your-gmail@gmail.com -s gmail_app_password -w) python3 daily_weather.py
GMAIL_APP_PASSWORD=$(security find-generic-password -a your-gmail@gmail.com -s gmail_app_password -w) python3 daily_la_weather.py
```

## Stack

- [Anthropic Claude API](https://docs.anthropic.com) — agent + market summary generation
- [Open-Meteo](https://open-meteo.com) — free weather API, no key required
- [yfinance](https://github.com/ranaroussi/yfinance) — market data
- [BeautifulSoup4](https://www.crummy.com/software/BeautifulSoup/) — headline scraping
- Gmail SMTP — email delivery
- macOS launchd — scheduling

## License

MIT
