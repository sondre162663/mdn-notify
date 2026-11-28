"""My Dragon Nest - reminder sender.
Runs every few minutes (GitHub Actions). Reads the game's queue
(MemoryStore sorted map "NotifyQueue_v1"), sends every reminder that is due
as a Roblox experience notification, and removes it from the queue.
Needs the secret ROBLOX_API_KEY (Open Cloud key with: memory-store sorted
map read + write, and user notifications write, for the universe below)."""
import json, os, time, urllib.request, urllib.parse, urllib.error

UNIVERSE = "10772403337"
MAP = "NotifyQueue_v1"
MESSAGES = {  # Creator Hub notification strings (Config.Notifications)
    "EggReady": "396f177d-98ba-e048-88f1-73698838c0d9",
    "FreeSpin": "0087dfaf-bd47-9b4c-a69d-5ca8cafad49d",
}
KEY = os.environ["ROBLOX_API_KEY"]
BASE = "https://apis.roblox.com/cloud/v2"


def call(method, url, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"x-api-key": KEY, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            txt = r.read().decode()
            return r.status, (json.loads(txt) if txt else {})
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:300]


def items():
    out, token = [], None
    while True:
        q = {"maxPageSize": "100"}
        if token:
            q["pageToken"] = token
        st, res = call("GET", f"{BASE}/universes/{UNIVERSE}/memory-store/sorted-maps/{MAP}/items?" + urllib.parse.urlencode(q))
        if st != 200:
            print("list failed", st, res)
            return out
        out += res.get("items", [])
        token = res.get("nextPageToken")
        if not token:
            return out


def main():
    now = time.time()
    sent = 0
    for it in items():
        user = it.get("id") or it.get("path", "").rsplit("/", 1)[-1]
        val = it.get("value") or {}
        if isinstance(val, str):
            try:
                val = json.loads(val)
            except ValueError:
                val = {}
        due = val.get("Due", 0)
        kind = val.get("Kind")
        if due > now or kind not in MESSAGES:
            continue
        st, res = call("POST", f"{BASE}/users/{user}/notifications", {
            "source": {"universe": f"universes/{UNIVERSE}"},
            "payload": {"message_id": MESSAGES[kind], "type": "MOMENT"},
            "join_experience": {"launch_data": f"notify_{kind}"},
            "analytics_data": {"category": kind},
        })
        if st in (200, 201):
            sent += 1
        elif not (st == 400 and "opted" in str(res)):
            print("send failed", user, kind, st, res)
        # remove it either way (one try per reminder)
        call("DELETE", f"{BASE}/universes/{UNIVERSE}/memory-store/sorted-maps/{MAP}/items/{urllib.parse.quote(str(user))}")
    print(f"done, sent {sent}")


if __name__ == "__main__":
    main()
