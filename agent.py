import anthropic
from anthropic import beta_tool
from datetime import datetime
import httpx

client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from env

_WMO = {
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


# --- Define your tools ---

@beta_tool
def get_weather(location: str = "Landaff, NH 03585") -> str:
    """Get the 48-hour weather forecast for Landaff, NH 03585.

    Args:
        location: Location name (informational; always fetches Landaff, NH 03585)
    """
    url = (
        "https://api.open-meteo.com/v1/forecast"
        "?latitude=44.0765&longitude=-71.9314"
        "&hourly=temperature_2m,apparent_temperature,weathercode"
        ",precipitation_probability,windspeed_10m"
        "&forecast_days=2"
        "&temperature_unit=fahrenheit"
        "&windspeed_unit=mph"
        "&precipitation_unit=inch"
        "&timezone=America%2FNew_York"
    )
    resp = httpx.get(url, timeout=10)
    resp.raise_for_status()
    hourly = resp.json()["hourly"]

    lines = ["48-Hour Forecast — Landaff, NH 03585\n"]
    for i, t in enumerate(hourly["time"]):
        dt = datetime.fromisoformat(t)
        condition = _WMO.get(hourly["weathercode"][i], f"Code {hourly['weathercode'][i]}")
        lines.append(
            f"{dt.strftime('%a %b %d %I:%M %p')}: "
            f"{hourly['temperature_2m'][i]:.0f}°F "
            f"(feels {hourly['apparent_temperature'][i]:.0f}°F), "
            f"{condition}, "
            f"{hourly['precipitation_probability'][i]}% precip, "
            f"wind {hourly['windspeed_10m'][i]:.0f} mph"
        )
    return "\n".join(lines)


@beta_tool
def get_la_weather(location: str = "Los Angeles, CA") -> str:
    """Get the 36-hour weather forecast for Los Angeles, California in Celsius.

    Args:
        location: Location name (informational; always fetches Los Angeles, CA)
    """
    url = (
        "https://api.open-meteo.com/v1/forecast"
        "?latitude=34.0522&longitude=-118.2437"
        "&hourly=temperature_2m,apparent_temperature,weathercode"
        ",precipitation_probability,windspeed_10m"
        "&forecast_days=2"
        "&temperature_unit=celsius"
        "&windspeed_unit=kmh"
        "&precipitation_unit=mm"
        "&timezone=America%2FLos_Angeles"
    )
    resp = httpx.get(url, timeout=10)
    resp.raise_for_status()
    hourly = resp.json()["hourly"]

    lines = ["Доброго ранку, красунечко!\n\n36-Hour Forecast — Los Angeles, CA\n"]
    for i, t in enumerate(hourly["time"][:36]):
        dt = datetime.fromisoformat(t)
        condition = _WMO.get(hourly["weathercode"][i], f"Code {hourly['weathercode'][i]}")
        lines.append(
            f"{dt.strftime('%a %b %d %I:%M %p')}: "
            f"{hourly['temperature_2m'][i]:.0f}°C "
            f"(feels {hourly['apparent_temperature'][i]:.0f}°C), "
            f"{condition}, "
            f"{hourly['precipitation_probability'][i]}% precip, "
            f"wind {hourly['windspeed_10m'][i]:.0f} km/h"
        )
    return "\n".join(lines)


@beta_tool
def calculate(expression: str) -> str:
    """Evaluate a simple math expression safely.

    Args:
        expression: A math expression, e.g. '2 + 2' or '100 * 1.15'
    """
    try:
        # safe_eval: only allow numbers and basic operators
        allowed = set("0123456789+-*/.() ")
        if not all(c in allowed for c in expression):
            return "Error: only basic math operators allowed"
        result = eval(expression, {"__builtins__": {}})  # noqa: S307
        return str(result)
    except Exception as e:
        return f"Error: {e}"


# --- Run the agent ---

def run_agent(user_message: str) -> None:
    print(f"\nUser: {user_message}")
    print("-" * 40)

    runner = client.beta.messages.tool_runner(
        model="claude-opus-4-6",
        max_tokens=16000,
        tools=[get_weather, get_la_weather, calculate],
        messages=[{"role": "user", "content": user_message}],
    )

    for message in runner:
        for block in message.content:
            if block.type == "text":
                print(f"Claude: {block.text}")


if __name__ == "__main__":
    # Try a few prompts
    run_agent("What's the weather like in Paris and Tokyo?")
    run_agent("If I have $1,250 and spend 18% of it, how much is left?")
    run_agent("What's the weather in London, and what's 15% tip on a £45 bill?")
