#!/usr/bin/env python3
"""APTECH TECHARENA - LAN quiz portal. Made by Eclipxor."""
import sys, exam, base64, csv, ipaddress, hashlib, io, json, os, random, re, secrets, socket, threading, time, zipfile
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE = os.path.dirname(os.path.abspath(__file__))
QFILE = os.path.join(BASE, "questions.txt")
UFILE = os.path.join(BASE, "users.json")
ICONS = "🦊🐯🐼🦁🐸🐙🦉🐺🐲🦅🐬🦄"
NFILE = os.path.join(BASE, "network.json")

def network():
    net = {"port": 8000, "bind": "0.0.0.0", "allow": ""}
    try:
        with open(NFILE) as f:
            net.update(json.load(f))
    except (OSError, ValueError):
        pass
    net["port"] = int(os.environ.get("PORT", net["port"]))
    return net

def allowed(ip, allow):
    a = ipaddress.ip_address(ip)
    return not allow or a.is_loopback or a in ipaddress.ip_network(allow, strict=False)

def lan_ip():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("10.255.255.255", 1)); return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"

def strong(pw):
    return len(pw) >= 8 and re.search("[A-Za-z]", pw) and re.search("[0-9]", pw)
rooms, admins, lock = {}, {}, threading.Lock()

def users():
    try:
        with open(UFILE, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}

def save_user(u, name, password, role):
    salt = secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 200_000).hex()
    u[name] = {"salt": salt, "hash": h, "role": role}
    with open(UFILE, "w", encoding="utf-8") as f:
        json.dump(u, f)

def check(name, password):
    x = users().get(name)
    if not x:
        return False
    h = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(x["salt"]), 200_000).hex()
    return secrets.compare_digest(h, x["hash"])

def rows_from(data):
    if data[:2] != b"PK":  # CSV
        return list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
    z = zipfile.ZipFile(io.BytesIO(data))
    if sum(i.file_size for i in z.infolist()) > 20_000_000:
        raise ValueError
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    text = lambda e: "".join(t.text or "" for t in e.iter(ns + "t"))
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        shared = [text(s) for s in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(ns + "si")]
    rows = []
    for row in ET.fromstring(z.read("xl/worksheets/sheet1.xml")).iter(ns + "row"):
        cells = [""] * 6
        for c in row.iter(ns + "c"):
            col = re.match("[A-Z]+", c.get("r")).group()
            if col not in list("ABCDEF"):
                continue
            v = c.findtext(ns + "v", "")
            cells[ord(col) - 65] = shared[int(v)] if c.get("t") == "s" else (text(c) if c.get("t") == "inlineStr" else v)
        rows.append(cells)
    return rows

def add_rows(rows):
    have = {(q["topic"], q["q"]) for q in bank()}
    new, bad = [], []
    for n, row in enumerate(rows, 1):
        c = [" ".join(str(x).replace("|", "/").split()) for x in row[:6]]
        if not any(c) or c[0].lower() == "topic":
            continue
        if len(c) < 6 or not all(c) or len(set(c[2:])) < 4 or c[0].startswith("#"):
            bad.append(n)
        elif (c[0], c[1]) not in have:
            have.add((c[0], c[1])); new.append("|".join(c))
    if new:
        with open(QFILE, "a", encoding="utf-8") as f:
            f.write("".join("\n" + x for x in new))
    return {"added": len(new), "bad": bad[:20]}

def parse(text):
    out = []
    for line in text.splitlines():
        p = [x.strip() for x in line.split("|")]
        if len(p) == 6 and all(p) and not line.startswith("#"):
            out.append({"topic": p[0], "q": p[1], "answer": p[2], "options": p[2:]})
    return out

def bank():
    with open(QFILE, encoding="utf-8-sig") as f:
        return parse(f.read())

def reveal(r):
    if r["status"] == "question":
        r["status"] = "reveal"
        done = {x["pid"] for x in r["replies"]}
        for pid, p in r["players"].items():
            if pid not in done:
                p["streak"] = 0

def next_q(r):
    r["i"] += 1
    if r["i"] >= len(r["qs"]):
        r["status"] = "end"
        return
    q = r["qs"][r["i"]]
    r["options"] = random.sample(q["options"], len(q["options"]))
    r["status"], r["start"], r["replies"] = "question", time.time(), []

def board(r):
    ps = sorted(r["players"].values(), key=lambda p: (-p["score"], p["time"]))
    return [{"name": p["icon"] + " " + p["name"], "streak": p["streak"], "score": p["score"], "correct": p["correct"]} for p in ps]

def state(r, pid, admin):
    if r["status"] == "question":
        if time.time() - r["start"] >= r["secs"] or (r["players"] and len(r["replies"]) >= len(r["players"])):
            reveal(r)
    s = {"status": r["status"], "code": r["code"], "count": len(r["players"]),
         "n": r["i"] + 1, "total": len(r["qs"]), "board": board(r)}
    if admin:
        s["names"] = [p["name"] for p in r["players"].values()]
    if pid in r["players"]:
        s["me"] = r["players"][pid]["name"]
    if r["status"] in ("question", "reveal"):
        q = r["qs"][r["i"]]
        s.update(q=q["q"], topic=q["topic"], options=r["options"],
                 left=max(0, int(r["secs"] - (time.time() - r["start"]))))
        mine = [x for x in r["replies"] if x["pid"] == pid]
        if mine:
            s["mine"] = {"pos": mine[0]["pos"], "choice": mine[0]["choice"]}
        if admin or r["status"] == "reveal":
            hide = {"pid"} if r["status"] == "reveal" else {"pid", "ok", "pts", "choice"}
            s["replies"] = [{k: v for k, v in x.items() if k not in hide} for x in r["replies"]]
        if r["status"] == "reveal":
            s["answer"] = q["answer"]
    return s

fails = {}

def blocked(key, add=False):
    now = time.time()
    hits = [t for t in fails.get(key, []) if now - t < 300]
    if add:
        hits.append(now)
    fails[key] = hits
    return len(hits) >= 8

def api(d, ip="local"):
    a = d.get("action")
    u = users()
    me, until = admins.get(d.get("token"), (None, 0))
    me = me if time.time() < until else None
    admin = me in u
    if a == "login":
        name = str(d.get("user", "")).strip().lower()
        if blocked(("login", ip)):
            return {"error": "Too many attempts. Wait 5 minutes."}
        if not check(name, str(d.get("password", ""))):
            blocked(("login", ip), True)
            time.sleep(1)
            return {"error": "Wrong username or password."}
        t = secrets.token_hex(16); admins[t] = (name, time.time() + 8 * 3600)
        return {"token": t, "role": u[name]["role"]}
    with lock:
        if str(a).startswith("x_"):
            return exam.handle(sys.modules[__name__], d, me if admin else None, ip)
        if a in ("users", "adduser", "deluser", "password", "upload", "network"):
            if not admin:
                return {"error": "Admin login needed.", "logout": True}
            if a == "upload":
                try:
                    return add_rows(rows_from(base64.b64decode(d.get("data", ""))))
                except Exception:
                    return {"error": "Could not read that file. Use the .xlsx template or a UTF-8 CSV."}
            name, pw = str(d.get("user", "")).strip().lower(), str(d.get("password", ""))
            if a == "password":
                if not check(me, str(d.get("old", ""))):
                    time.sleep(1)
                    return {"error": "Current password is wrong."}
                if not strong(pw):
                    return {"error": "New password needs 8+ characters with letters and numbers."}
                save_user(u, me, pw, u[me]["role"])
                for t in [t for t, n in admins.items() if n[0] == me and t != d.get("token")]:
                    del admins[t]
                return {}
            if u[me]["role"] != "superuser":
                return {"error": "Only the superuser can manage users."}
            if a == "network":
                net = network()
                if d.get("save"):
                    try:
                        port, bind, allow = int(d["port"]), str(d["bind"]).strip(), str(d["allow"]).strip()
                        ipaddress.ip_address(bind)
                        if not 1024 <= port <= 65535 or not allowed(ip if ip != "local" else "127.0.0.1", allow):
                            raise ValueError
                    except (KeyError, ValueError):
                        return {"error": "Invalid: port 1024-65535, a valid listen IP, and an allowed network that includes you."}
                    net = {"port": port, "bind": bind, "allow": allow}
                    with open(NFILE, "w") as f:
                        json.dump(net, f)
                return {**net, "link": f"http://{lan_ip()}:{net['port']}"}
            if a == "adduser":
                if not re.fullmatch("[a-z0-9_.]{3,20}", name) or name in u or not strong(pw):
                    return {"error": "Need a new username (3-20 letters or numbers) and a password of 8+ characters with letters and numbers."}
                save_user(u, name, pw, "superuser" if d.get("role") == "superuser" else "admin")
            if a == "deluser" and name in u and name not in (me, "superadmin"):
                del u[name]
                for t in [t for t, n in admins.items() if n[0] == name]:
                    del admins[t]
                with open(UFILE, "w", encoding="utf-8") as f:
                    json.dump(u, f)
            return {"users": {k: v["role"] for k, v in users().items()}}
        if a in ("topics", "create", "import"):
            if not admin:
                return {"error": "Admin login needed.", "logout": True}
            if a == "import":
                return add_rows([x.split("|") for x in str(d.get("text", "")).splitlines()])
            qs = bank()
            if a == "topics":
                t = {}
                for q in qs:
                    t[q["topic"]] = t.get(q["topic"], 0) + 1
                return {"topics": t}
            qs = [q for q in qs if q["topic"] in d.get("topics", [])]
            if not qs:
                return {"error": "Pick at least one topic."}
            random.shuffle(qs)
            code = str(secrets.randbelow(900000) + 100000)
            rooms[code] = {"code": code, "qs": qs[:max(1, int(d.get("count", 10)))],
                           "secs": min(120, max(10, int(d.get("secs", 30)))),
                           "owner": me, "players": {}, "status": "lobby", "i": -1, "replies": []}
            return {"code": code}
        if blocked(("code", ip)):
            return {"error": "Too many wrong codes. Wait 5 minutes."}
        r = rooms.get(str(d.get("code", "")))
        if not r:
            if a == "join":
                blocked(("code", ip), True)
            return {"error": "No quiz found with that code.", "gone": True}
        pid = d.get("pid")
        admin = admin and (me == r["owner"] or u[me]["role"] == "superuser")
        if a == "join":
            name = " ".join(str(d.get("name", "")).split())[:24]
            if not name or any(p["name"].lower() == name.lower() for p in r["players"].values()):
                return {"error": "Enter a name that nobody else is using."}
            if len(r["players"]) >= 200:
                return {"error": "This quiz is full."}
            pid = secrets.token_hex(12)
            r["players"][pid] = {"name": name, "icon": random.choice(ICONS), "streak": 0, "score": 0, "correct": 0, "time": 0.0}
            return {"pid": pid}
        if a == "end" and admin:
            reveal(r); r["status"] = "end"
        if a == "next" and admin:
            if r["status"] == "question":
                reveal(r)
            elif r["status"] != "end":
                next_q(r)
        if a == "answer" and pid in r["players"]:
            state(r, pid, False)  # closes the question if time is up
            if r["status"] == "question" and d.get("choice") in r["options"] and not any(x["pid"] == pid for x in r["replies"]):
                took = round(time.time() - r["start"], 2)
                ok = d["choice"] == r["qs"][r["i"]]["answer"]
                rank = 1 + sum(x["ok"] for x in r["replies"])
                pts = max(1000 - (rank - 1) * 100, 500) if ok else 0
                p = r["players"][pid]
                p["streak"] = p["streak"] + 1 if ok else 0
                pts += min(max(p["streak"] - 1, 0) * 100, 300)
                p["score"] += pts; p["correct"] += ok; p["time"] += took if ok else 0
                r["replies"].append({"pid": pid, "pos": len(r["replies"]) + 1, "name": p["icon"] + " " + p["name"],
                                     "choice": d["choice"], "ok": ok, "secs": took, "pts": pts})
        s = state(r, pid, admin)
        if pid in r["players"]:
            s["rank"] = 1 + [x["name"] for x in s["board"]].index(r["players"][pid]["icon"] + " " + r["players"][pid]["name"])
        if s["status"] == "end":
            s["topics"] = sorted({q["topic"] for q in r["qs"]})
        if s["status"] == "question":
            s["board"] = []
            s.pop("rank", None)  # scores would leak who was right
        return s

class H(BaseHTTPRequestHandler):
    timeout = 15
    def send(self, body, kind):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        if not allowed(self.client_address[0], network()["allow"]):
            return self.send_error(403)
        files = {"/exam.html": "text/html; charset=utf-8", "/cert.js": "text/javascript", "/Demo_Exam.xlsx": "application/octet-stream", "/logo.png": "image/png", "/Quiz_Template.xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}
        name = self.path[1:] if self.path in files else "index.html"
        if self.path.startswith("/logo.png"):
            path = exam.LOGO if os.path.exists(exam.LOGO) else os.path.join(BASE, "logo.png")
            with open(path, "rb") as f:
                data = f.read()
            return self.send(data, "image/png" if data[:4] == b"\x89PNG" else "image/jpeg")
        with open(os.path.join(BASE, name), "rb") as f:
            self.send(f.read(), files.get(self.path, "text/html; charset=utf-8"))
    def do_POST(self):
        if not allowed(self.client_address[0], network()["allow"]):
            return self.send_error(403)
        try:
            n = int(self.headers.get("Content-Length", 0))
            if not 0 < n <= 3_000_000:
                raise ValueError
            out = api(json.loads(self.rfile.read(n)), self.client_address[0])
        except Exception:
            out = {"error": "Bad request."}
        self.send(json.dumps(out).encode(), "application/json")
    def log_message(self, *a):
        pass

if __name__ == "__main__":
    if not users():
        pw = os.environ.get("ADMIN_PASSWORD") or secrets.token_hex(5)
        save_user({}, "superadmin", pw, "superuser")
        print(f"\n FIRST RUN - write this down: username superadmin, password {pw}")
    net = network()
    try:
        server = ThreadingHTTPServer((net["bind"], net["port"]), H)
    except OSError:
        print(" Saved network setting failed, using port 8000 on all networks.")
        net.update(bind="0.0.0.0", port=8000)
        server = ThreadingHTTPServer(("0.0.0.0", 8000), H)
    host = lan_ip() if net["bind"] == "0.0.0.0" else net["bind"]
    print(f"\n APTECH TECHARENA  |  made by Eclipxor\n Students: http://{host}:{net['port']}\n Admin:    http://{host}:{net['port']}/#admin\n")
    server.serve_forever()
