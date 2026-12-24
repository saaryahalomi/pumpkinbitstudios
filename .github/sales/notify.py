import base64
import hashlib
import json
import os
import re
import sys
import time
from urllib.parse import quote
from urllib.request import Request, urlopen
from urllib.error import HTTPError

env = os.environ
WAIT = "Waiting for payment"


def api(url, body=None, key=None, timeout=20):
    headers = {"Authorization": "Bearer " + env["MAIL_KEY" if key else "ACCESS"],
               "Content-Type": "application/json", "User-Agent": "PumpkinBit/1"}
    if key:
        headers["Idempotency-Key"] = key
    data = json.dumps(body).encode() if body is not None else None
    with urlopen(Request(url, data, headers), timeout=timeout) as response:
        return json.load(response)


def send(key, title, text):
    result = api("https://api.resend.com/emails", {
        "from": "PumpkinBit Studios <onboarding@resend.dev>",
        "to": [env["MAIL_TO"]], "subject": title, "text": text}, key)
    if not result.get("id"):
        raise ValueError("Email not accepted")


def process(event, games):
    note = event.get("oneTimeProductNotification", {})
    if note.get("notificationType") != 1:
        return "Ignored other event"
    package = event["packageName"]
    if package not in games:
        raise ValueError("Unknown package")
    token = quote(note["purchaseToken"], safe="")
    purchase = api("https://androidpublisher.googleapis.com/androidpublisher/v3/"
                   f"applications/{package}/purchases/productsv2/tokens/{token}")
    if "testPurchaseContext" in purchase:
        return "Ignored test"
    state = purchase["purchaseStateContext"]["purchaseState"]
    if state == "CANCELLED":
        return "Ignored cancellation"
    if state == "PENDING":
        # Slow payment (e.g. cash). Leave it in the queue and check again later.
        return WAIT
    if state != "PURCHASED":
        raise ValueError("Unconfirmed purchase")
    products = [item["productId"] for item in purchase["productLineItem"]]
    if note.get("sku") and note["sku"] not in products:
        raise ValueError("Product mismatch")
    order = purchase.get("orderId") or token
    key = hashlib.sha256(f"{package}:{order}".encode()).hexdigest()
    send(key, "🎃 New purchase | " + games[package],
         "Products: " + ", ".join(products) + "\nCountry: " +
         purchase.get("regionCode", "?") + "\nTime: " +
         purchase.get("purchaseCompletionTime", "?") +
         "\nOrder: " + purchase.get("orderId", "Unavailable"))
    return "Accepted by mail provider"


def main():
    games = json.loads(env["GAMES"])
    sub = env["SUB"]
    if not (isinstance(games, dict) and games and
            all(re.fullmatch(r'[A-Za-z0-9_.]+', p) for p in games) and
            re.fullmatch(r'projects/[\w-]+/subscriptions/[\w.-]+', sub)
            and env["MAIL_KEY"] and env["MAIL_TO"] and env["ACCESS"]):
        raise ValueError("Invalid configuration")
    url = "https://pubsub.googleapis.com/v1/" + sub
    if env.get("SMOKE") == "true":
        permission = "pubsub.subscriptions.consume"
        if permission not in api(url + ":testIamPermissions",
                                 {"permissions": [permission]}).get("permissions", []):
            raise PermissionError()
        send("sample-" + str(time.time_ns()), "PumpkinBit | TEST", "Mail test only. No sale.")
        return
    try:
        # With an empty queue Google holds this request open for about 20 seconds.
        batch = api(url + ":pull", {"maxMessages": 10}, timeout=90)
    except TimeoutError:
        # Nothing was acknowledged, so any sale stays queued for the next run.
        print("No new messages")
        return 0
    failed = False
    for msg in batch.get("receivedMessages", []):
        try:
            result = process(json.loads(base64.b64decode(msg["message"]["data"])), games)
            print(result)
            if result != WAIT:
                api(url + ":acknowledge", {"ackIds": [msg["ackId"]]})
        except Exception as exc:
            report(exc)
            failed = True
    return int(failed)


def report(exc):
    # Never print a URL containing a Play purchase token.
    print("Check configuration or retry:", type(exc).__name__,
          exc.code if isinstance(exc, HTTPError) else "", file=sys.stderr)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        report(error)
        sys.exit(1)
