#!/bin/bash
# Wrapper for daily_la_weather.py — reads GMAIL_APP_PASSWORD from macOS Keychain

GMAIL_APP_PASSWORD=$(security find-generic-password -a your-gmail@gmail.com -s gmail_app_password -w 2>/dev/null)

if [ -z "$GMAIL_APP_PASSWORD" ]; then
    echo "ERROR: GMAIL_APP_PASSWORD not found in Keychain. Run:" >&2
    echo "  security add-generic-password -a your-gmail@gmail.com -s gmail_app_password -w 'YOUR_APP_PASSWORD'" >&2
    exit 1
fi

export GMAIL_APP_PASSWORD
cd /path/to/agent-demo
/Library/Frameworks/Python.framework/Versions/3.14/bin/python3 daily_la_weather.py
