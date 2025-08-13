import os
import time
from datetime import datetime, timezone
import pandas as pd
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager

# ===== USER SETTINGS =====
HEADLESS = True
TOP_N_COINS = 10
CSV_FILE = "crypto_log.csv"

# Threshold Filters (set None to disable)
PRICE_THRESHOLD = None  # e.g., 50000
CHANGE_THRESHOLD = None  # e.g., 10 for 10% gain in 24h

# Price Alerts (coin name -> alert price)
PRICE_ALERTS = {
    "Bitcoin": 60000,
    "Ethereum": 3500
}

# Portfolio (coin name -> quantity held)
PORTFOLIO = {
    "Bitcoin": 0.5,
    "Ethereum": 2,
    "Cardano": 1000
}

# =========================

def build_driver():
    opts = Options()
    if HEADLESS:
        opts.add_argument("--headless=new")
        opts.add_argument("--disable-gpu")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--window-size=1920,1080")
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    opts.add_experimental_option("useAutomationExtension", False)
    return webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=opts)

def normalize_number(s):
    if not s:
        return float("nan")
    s = s.strip().replace(",", "").replace("$", "")
    mult = {"K": 1e3, "M": 1e6, "B": 1e9}
    if s[-1] in mult:
        try:
            return float(s[:-1]) * mult[s[-1]]
        except:
            return float("nan")
    try:
        return float(s)
    except:
        return float("nan")

def normalize_coin_name(name):
    return name.strip().split(" ")[0]  # Keep only main name, no ticker

def fetch_top_coins(driver, n):
    driver.get("https://coinmarketcap.com/")
    time.sleep(5)
    rows = driver.find_elements(By.XPATH, "//table/tbody/tr")
    coins = []
    for row in rows[:n]:
        try:
            name = row.find_element(By.XPATH, "./td[3]//p").text.strip()
            name = normalize_coin_name(name)  # Normalize
            price_text = row.find_element(By.XPATH, "./td[4]//span").text.strip()
            change_text = row.find_element(By.XPATH, "./td[5]//span").text.strip()
            mc_elem = row.find_element(By.XPATH, "./td[8]//span")
            mc_text = mc_elem.text.strip() or mc_elem.get_attribute("data-sort") or ""

            price = normalize_number(price_text)
            change_24h = normalize_number(change_text.replace("%", ""))
            market_cap = normalize_number(mc_text)

            coins.append({
                "coin": name,
                "price": price,
                "change_24h_pct": change_24h,
                "market_cap": market_cap
            })
        except Exception as e:
            print("Error parsing row:", e)
    return coins

def append_to_csv(file, data):
    df = pd.DataFrame(data)
    if df.empty:
        return
    df.insert(0, "timestamp", datetime.now(timezone.utc).isoformat())
    df.to_csv(file, mode="a" if os.path.exists(file) else "w",
              header=not os.path.exists(file), index=False)

def apply_filters(data):
    df = pd.DataFrame(data)
    if df.empty:
        return []
    if PRICE_THRESHOLD is not None:
        df = df[df["price"] >= PRICE_THRESHOLD]
    if CHANGE_THRESHOLD is not None:
        df = df[df["change_24h_pct"] >= CHANGE_THRESHOLD]
    return df.to_dict(orient="records")

def check_price_alerts(data):
    for coin in data:
        name = coin["coin"]
        if name in PRICE_ALERTS and coin["price"] >= PRICE_ALERTS[name]:
            print(f"ALERT: {name} price is ${coin['price']:,.2f} (>= {PRICE_ALERTS[name]})")

def calculate_portfolio_value(data):
    total = 0
    for coin in data:
        name = coin["coin"]
        if name in PORTFOLIO:
            value = PORTFOLIO[name] * coin["price"]
            total += value
            print(f"{name}: {PORTFOLIO[name]} × ${coin['price']:,.2f} = ${value:,.2f}")
    print(f"Total Portfolio Value: ${total:,.2f}")

def main():
    driver = build_driver()
    try:
        coins = fetch_top_coins(driver, TOP_N_COINS)
        if not coins:
            print("No data found. Check layout/connection.")
            return

        append_to_csv(CSV_FILE, coins)
        print(f"Logged {len(coins)} coins to {CSV_FILE}")

        filtered = apply_filters(coins)
        if filtered:
            print("\nCoins passing filters:")
            for c in filtered:
                print(f"- {c['coin']}: Price ${c['price']}, Change {c['change_24h_pct']}%")
        else:
            print("\nNo coins passed the filters.")

        check_price_alerts(coins)
        print()
        calculate_portfolio_value(coins)

    except KeyboardInterrupt:
        print("\n[INFO] Script interrupted by user. Exiting gracefully.")
    finally:
        driver.quit()

if __name__ == "__main__":
    main()
