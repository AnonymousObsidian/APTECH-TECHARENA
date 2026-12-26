"""Exam portal logic. Made by Eclipxor."""
import base64, hashlib, json, os, random, re, secrets, time

FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "exams.json")
tokens = {}
HERE = os.path.dirname(FILE)
BFILE, LOGO = os.path.join(HERE, "brand.json"), os.path.join(HERE, "custom_logo")

def brand():
    try:
        with open(BFILE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"institute": "Aptech Learning", "portal": "APTECH TECHARENA"}
CERT = {"quiz": "Certificate of Achievement", "part": "Certificate of Participation", "exam": "Certificate of Completion",
        "line": "This certificate is proudly presented to", "sign1": "Instructor", "name1": "", "sign2": "Centre Manager",
        "name2": "", "border": "#0d1b47", "accent": "#fdb017"}

def load():
    try:
        with open(FILE, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"students": {}, "exams": {}, "results": {}, "cert": {}}

def store(db):
    with open(FILE + ".tmp", "w", encoding="utf-8") as f:
        json.dump(db, f)
    os.replace(FILE + ".tmp", FILE)

def digest(pw, salt):
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 100_000).hex()

def finish(e, r):
    r["correct"] = sum(r["answers"].get(str(i)) == e["questions"][i]["answer"] for i in r["order"])
    r["percent"] = round(100 * r["correct"] / len(r["order"]))
    r["passed"] = r["percent"] >= e["pass"]
    r["done"], r["cert_id"] = time.strftime("%d/%m/%Y"), secrets.token_hex(4).upper()

def expire(db):
    changed = False
    for eid, rs in db["results"].items():
        e = db["exams"][eid]
        for r in rs.values():
            if not r.get("done") and time.time() > r["start"] + e["minutes"] * 60 + 10:
                finish(e, r); changed = True
    if changed:
        store(db)

def handle(s, d, staff, ip):
    a, db = d["action"], load()
    expire(db)
    cert = {**CERT, **db["cert"], **brand()}
    if a == "x_savebrand":
        if not staff or s.users()[staff]["role"] != "superuser":
            return {"error": "Only the superuser can change branding."}
        new = {k: " ".join(str(d.get(k, "")).split())[:60] for k in ("institute", "portal")}
        if not all(new.values()):
            return {"error": "Enter both names."}
        try:
            data = base64.b64decode(d.get("logo") or "")
        except ValueError:
            return {"error": "Invalid logo file."}
        if data:
            if len(data) > 1_000_000 or not data.startswith((b"\x89PNG", b"\xff\xd8\xff")):
                return {"error": "Logo must be a PNG or JPG under 1 MB."}
            with open(LOGO, "wb") as f:
                f.write(data)
        if d.get("reset") and os.path.exists(LOGO):
            os.remove(LOGO)
        with open(BFILE, "w", encoding="utf-8") as f:
            json.dump(new, f)
        return {"brand": new}
    if a == "x_cert":
        return {"cert": cert}
    if a == "x_login":
        sid = str(d.get("id", "")).strip().lower()
        if s.blocked(("x", ip, sid)):
            return {"error": "Too many attempts. Wait 5 minutes."}
        x = db["students"].get(sid)
        if not x or not secrets.compare_digest(digest(str(d.get("password", "")), x["salt"]), x["hash"]):
            s.blocked(("x", ip, sid), True)
            return {"error": "Wrong ID or password."}
        t = secrets.token_hex(16); tokens[t] = sid
        return {"xt": t}
    if a.startswith("x_my"):
        sid = tokens.get(d.get("xt"))
        if sid not in db["students"]:
            return {"error": "Please log in again.", "logout": True}
        name, eid = db["students"][sid]["name"], str(d.get("eid"))
        e = db["exams"].get(eid)
        r = db["results"].get(eid, {}).get(sid)
        if a == "x_mystart" and e and e["open"] and not r:
            order = random.sample(range(len(e["questions"])), len(e["questions"]))
            r = {"name": name, "start": time.time(), "order": order, "answers": {}, "done": "",
                 "options": {str(i): random.sample(e["questions"][i]["options"], 4) for i in order}}
            db["results"].setdefault(eid, {})[sid] = r; store(db)
        if a in ("x_mysave", "x_mysubmit") and r and not r["done"]:
            r["answers"] = {str(i): str(v) for i, v in dict(d.get("answers", {})).items() if str(i) in r["options"]}
            if a == "x_mysubmit":
                finish(e, r)
            store(db)
        if a in ("x_mystart", "x_mysave") and r and not r["done"]:
            return {"paper": [{"i": i, "q": e["questions"][i]["q"], "options": r["options"][str(i)]} for i in r["order"]],
                    "answers": r["answers"], "left": int(r["start"] + e["minutes"] * 60 - time.time()), "title": e["title"], "eid": eid}
        out = []
        for k, e in db["exams"].items():
            r = db["results"].get(k, {}).get(sid)
            if e["open"] or r:
                item = {"eid": k, "title": e["title"], "minutes": e["minutes"], "pass": e["pass"], "count": len(e["questions"]),
                        "status": "done" if r and r["done"] else "running" if r else "new"}
                if item["status"] == "done":
                    item.update({x: r[x] for x in ("correct", "percent", "passed", "done", "cert_id")})
                out.append(item)
        return {"name": name, "exams": out, "cert": cert}
    if not staff:
        return {"error": "Staff login needed.", "logout": True}
    msg = ""
    if a == "x_students":
        n = 0
        for line in str(d.get("text", "")).splitlines():
            p = [v.strip() for v in line.split(",", 2)]
            if len(p) == 3 and re.fullmatch(r"[A-Za-z0-9_.-]{3,20}", p[0]) and p[1] and len(p[2]) >= 6:
                salt = secrets.token_hex(16)
                db["students"][p[0].lower()] = {"name": p[1][:40], "salt": salt, "hash": digest(p[2], salt)}; n += 1
        msg = f"{n} student IDs saved."
    elif a == "x_delstudent":
        db["students"].pop(d.get("id"), None)
    elif a == "x_create":
        try:
            rows = s.rows_from(base64.b64decode(d["data"]))
            qs = []
            for row in rows:
                c = [str(v).strip() for v in row[:6]]
                if len(c) == 6 and all(c) and len(set(c[2:])) == 4 and c[0].lower() != "topic":
                    qs.append({"q": c[1], "answer": c[2], "options": c[2:]})
            title, minutes, mark = str(d["title"]).strip()[:80], int(d["minutes"]), int(d["pass"])
            if not (qs and title and 1 <= minutes <= 300 and 1 <= mark <= 100):
                raise ValueError
        except Exception:
            return {"error": "Need a title, 1-300 minutes, pass 1-100 and a valid exam file."}
        db["exams"][secrets.token_hex(4)] = {"title": title, "minutes": minutes, "pass": mark, "questions": qs, "open": False}
        msg = f"Exam saved with {len(qs)} questions. Press Open to let students take it."
    elif a in ("x_toggle", "x_delete") and d.get("eid") in db["exams"]:
        if a == "x_toggle":
            db["exams"][d["eid"]]["open"] ^= True
        else:
            del db["exams"][d["eid"]]; db["results"].pop(d["eid"], None)
    elif a == "x_reset":
        db["results"].get(d.get("eid"), {}).pop(d.get("id"), None)
    elif a == "x_savecert":
        new = d.get("cert", {})
        db["cert"] = {k: str(new.get(k, v))[:80] for k, v in CERT.items()}
        cert, msg = {**db["cert"], **brand()}, "Certificate design saved."
    store(db)
    return {"msg": msg, "cert": cert, "students": {k: v["name"] for k, v in db["students"].items()},
            "exams": [{"eid": k, "title": e["title"], "open": e["open"], "count": len(e["questions"]),
                       "results": [{"id": i, **{x: r.get(x, "") for x in ("name", "percent", "passed", "done", "cert_id")}}
                                   for i, r in db["results"].get(k, {}).items()]} for k, e in db["exams"].items()]}
