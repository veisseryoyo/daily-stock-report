import os
import sys
from datetime import datetime, timezone

import requests

TIMEOUT = 10


def get_stock_data(symbol):
    api_key = os.environ.get('FINNHUB_KEY', '').strip()
    if not api_key:
        raise RuntimeError("FINNHUB_KEY is not configured")
    url = f"https://finnhub.io/api/v1/quote?symbol={symbol}&token={api_key}"
    response = requests.get(url, timeout=TIMEOUT)
    response.raise_for_status()
    data = response.json()
    price, d_change, p_change = data.get('c'), data.get('d'), data.get('dp')
    if not isinstance(price, (int, float)) or price <= 0 or d_change is None or p_change is None:
        raise ValueError(f"no valid quote for {symbol}")
    return price, d_change, p_change


def send_to_discord(message):
    webhook_url = os.environ.get('DISCORD_WEBHOOK', '').strip()
    if not webhook_url:
        raise RuntimeError("DISCORD_WEBHOOK is not configured")
    response = requests.post(webhook_url, json={"content": message}, timeout=TIMEOUT)
    response.raise_for_status()


def build_message(symbol, shares, price, d_change, p_change, today=None):
    today = today or datetime.now(timezone.utc).strftime("%d/%m/%Y")
    total_value = price * shares
    portfolio_change = d_change * shares
    status_icon = "🚀" if p_change > 0 else "🔻"
    color_line = "------------------------------------"
    return (
        f"**{status_icon} דוח יומי: {symbol} ({today})**\n"
        f"{color_line}\n"
        f"💰 **מחיר מניה:** `${price}`\n"
        f"📈 **שינוי יומי:** `{p_change}%`\n"
        f"{color_line}\n"
        f"💼 **התיק של יהונתן ({shares} מניות):**\n"
        f"💵 **שווי כולל:** `${total_value:,.2f}`\n"
        f"💸 **רווח/הפסד יומי:** `${portfolio_change:,.2f}`\n"
        f"{color_line}"
    )


def main():
    symbol = os.environ.get('REPORT_SYMBOL', 'T').strip() or 'T'
    try:
        shares = float(os.environ.get('REPORT_SHARES', '24'))
        if shares <= 0:
            raise ValueError
    except ValueError:
        print("REPORT_SHARES is not a positive number")
        return 1
    try:
        price, d_change, p_change = get_stock_data(symbol)
    except Exception as e:
        print(f"שגיאה במשיכת הנתונים: {type(e).__name__}")
        return 1
    try:
        send_to_discord(build_message(symbol, shares, price, d_change, p_change))
    except Exception as e:
        print(f"השליחה לדיסקורד נכשלה: {type(e).__name__}")
        return 1
    print("הדוח נשלח לדיסקורד והתקבל בהצלחה")
    return 0


if __name__ == "__main__":
    sys.exit(main())
