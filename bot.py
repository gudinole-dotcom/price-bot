import json, os, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

# Порог изменения в процентах
CRYPTO_LIMIT = 3.0
FIAT_LIMIT = 1.0

# ID монет на CoinGecko: можно добавлять свои
COINS = {"the-open-network": "GRAM", "bitcoin": "BTC", "ethereum": "ETH"}
FIAT = {"USD": "Доллар", "EUR": "Евро", "CNY": "Юань"}


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "price-bot"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def crypto():
    url = ("https://api.coingecko.com/api/v3/simple/price?vs_currencies=usd&ids="
           + ",".join(COINS))
    data = json.loads(get(url))
    return {name: (data[i]["usd"], "$") for i, name in COINS.items() if i in data}


def fiat():
    root = ET.fromstring(get("https://www.cbr.ru/scripts/XML_daily.asp"))
    result = {}
    for v in root.findall("Valute"):
        code = v.findtext("CharCode")
        if code in FIAT:
            value = float(v.findtext("VunitRate").replace(",", "."))
            result[FIAT[code]] = (value, "₽")
    return result


def send(text):
    url = f"https://api.telegram.org/bot{os.environ['TG_TOKEN']}/sendMessage"
    body = urllib.parse.urlencode({"chat_id": os.environ["TG_CHAT_ID"], "text": text})
    urllib.request.urlopen(url, body.encode(), timeout=30)


try:
    with open("state.json") as f:
        state = json.load(f)
except FileNotFoundError:
    state = {}

messages, ok = [], 0
for source, limit in ((crypto, CRYPTO_LIMIT), (fiat, FIAT_LIMIT)):
    try:
        prices = source()
        ok += 1
    except Exception as e:
        print("Ошибка источника:", source.__name__, e)
        continue
    for name, (price, sign) in prices.items():
        old = state.get(name)
        if old is None:
            messages.append(f"👀 {name}: {price:,.4f} {sign} — начал следить")
            state[name] = price
            continue
        change = (price - old) / old * 100
        if abs(change) >= limit:
            icon = "📈" if change > 0 else "📉"
            messages.append(f"{icon} {name}: {price:,.4f} {sign} ({change:+.2f}%)")
            state[name] = price

if messages:
    send("\n".join(messages))

with open("state.json", "w") as f:
    json.dump(state, f, ensure_ascii=False, indent=2)

if ok == 0:
    raise SystemExit("Ни один источник не ответил")
