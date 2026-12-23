#!/usr/bin/env python3
"""End-to-end test: real Jellyfin 12.4 container + mock ImmichFrame, replaying the Android TV app's requests.
Usage: ./build.sh && test/e2e.py [--keep]   (needs docker; uses host ports 8096 and 18099)
--keep leaves Jellyfin and the mock running until Ctrl-C (admin / test)."""
import http.client, http.server, json, os, shutil, struct, subprocess, sys, tempfile, threading, time, urllib.error, urllib.parse, urllib.request, uuid, zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JF, MOCK, NAME = "http://127.0.0.1:8096", "http://127.0.0.1:18099", "jf-immichframe-e2e"
PLUGIN = "6f0c3b1e-52a4-4c55-9d0e-3a1f7be2c9d4"
SECRET = "s3cret"
LANDSCAPE, PORTRAIT, VIDEO = (str(uuid.uuid4()) for _ in range(3))
TV = "Jellyfin for Android TV"
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
state = {"mode": "ok", "bad_auth": 0}


def png(w, h):
    rows = b"".join(b"\0" + b"".join(bytes((x * 255 // w, y * 255 // h, 255 if (x // 80 + y // 80) % 2 else 60)) for x in range(w)) for y in range(h))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows, 1)) + chunk(b"IEND", b"")


IMAGES = {LANDSCAPE: png(800, 600), PORTRAIT: png(600, 800)}


class Mock(http.server.BaseHTTPRequestHandler):
    """Same routes, auth and JSON shape as ImmichFrame's AssetController."""
    def log_message(self, *a): pass

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if self.headers.get("Authorization") != f"Bearer {SECRET}":
            state["bad_auth"] += 1
            return self.send_error(401)
        if state["mode"] == "down":
            return self.send_error(502)
        if path == "/api/Asset":
            asset = lambda i, t, city: {"id": i, "type": t, "localDateTime": "2024-08-12T10:00:00+00:00", "exifInfo": {"city": city}}
            body = [] if state["mode"] == "empty" else [asset(LANDSCAPE, "IMAGE", "Rome"), asset(VIDEO, "VIDEO", None), asset(PORTRAIT, "IMAGE", None)]
            return self.reply(json.dumps(body).encode(), "application/json")
        parts = path.split("/")
        if len(parts) == 5 and parts[4] == "Asset" and parts[3] in IMAGES:
            return self.reply(IMAGES[parts[3]], "image/png")
        self.send_error(404)

    def reply(self, body, ctype):
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def call(method, path, body=None, token=None, client="e2e"):
    auth = f'MediaBrowser Client="{client}", Device="e2e", DeviceId="{client.replace(" ", "")}", Version="1.0"' + (f', Token="{token}"' if token else "")
    req = urllib.request.Request(JF + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Authorization": auth, "Content-Type": "application/json"})
    try:
        with opener.open(req, timeout=30) as r:
            data = r.read()
            return r.status, (json.loads(data) if data and "json" in r.headers.get("Content-Type", "") else data)
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def running():
    return subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", NAME], capture_output=True, text=True).stdout.strip() == "true"


def wait(what, fn, seconds=40):
    end = time.time() + seconds
    while time.time() < end:
        try:
            if result := fn():
                return result
        except (OSError, http.client.HTTPException):  # also: startup server going away mid-response
            if not running():
                break
        time.sleep(0.3)
    sys.exit(f"failed waiting for: {what}\n" + subprocess.run(["docker", "logs", "--tail", "25", NAME], capture_output=True, text=True, errors="replace").stdout)


def login(user, client):
    status, r = call("POST", "/Users/AuthenticateByName", {"Username": user, "Pw": "test"}, client=client)
    assert status == 200, (status, r)
    return r["AccessToken"], r["User"]["Id"]


# Exactly what DreamViewModel.kt sends
SCREENSAVER = ("/Items?includeItemTypes=Movie&includeItemTypes=Series&recursive=true&sortBy=Random&limit=60"
               "&imageTypes=Backdrop&maxOfficialRating=13&hasParentalRating=true")
failures = 0


def check(name, ok, detail=""):
    global failures
    failures += not ok
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"   {detail}"))


def main():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 18099), Mock)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    tmp = tempfile.mkdtemp(prefix="jf-e2e-")
    plugin = next(d for d in os.listdir(f"{ROOT}/dist") if d.startswith("ImmichFrame Screensaver_") and not d.endswith(".zip"))
    shutil.copytree(f"{ROOT}/dist/{plugin}", f"{tmp}/config/plugins/{plugin}")
    movie = f"{tmp}/media/Real Movie (2020)"
    os.makedirs(movie)
    os.makedirs(f"{tmp}/cache")
    open(f"{movie}/Real Movie (2020).mkv", "wb").write(b"\0" * 4096)
    open(f"{movie}/movie.nfo", "w").write("<movie><title>Real Movie</title><mpaa>PG</mpaa></movie>")
    open(f"{movie}/backdrop.png", "wb").write(png(320, 180))
    subprocess.run(["docker", "run", "-d", "--name", NAME, "--network", "host", "-u", f"{os.getuid()}:{os.getgid()}",
                    "-v", f"{tmp}/config:/config", "-v", f"{tmp}/media:/media:ro", "-v", f"{tmp}/cache:/cache", "jellyfin/jellyfin:12.4"],
                   check=True, stdout=subprocess.DEVNULL)
    try:
        run()
        if "--keep" in sys.argv:
            print(f"{JF}  admin / test   Ctrl-C to stop")
            threading.Event().wait()
    except KeyboardInterrupt:
        pass
    finally:
        logs = subprocess.run(["docker", "logs", NAME], capture_output=True, text=True)
        lines = [l for l in (logs.stdout + logs.stderr).splitlines() if "ImmichFrame" in l]
        print("--- plugin log lines\n" + "\n".join(lines[:12]))
        check("secret never logged", SECRET not in logs.stdout + logs.stderr)
        subprocess.run(["docker", "rm", "-f", NAME], stdout=subprocess.DEVNULL)
        shutil.rmtree(tmp, ignore_errors=True)
    print("OK" if not failures else f"{failures} FAILED")
    sys.exit(bool(failures))


def run():
    wait("jellyfin start", lambda: call("GET", "/health") == (200, b"Healthy") and call("GET", "/Startup/User")[0] == 200)
    call("POST", "/Startup/Configuration", {"UICulture": "en-US", "MetadataCountryCode": "US", "PreferredMetadataLanguage": "en"})
    call("POST", "/Startup/User", {"Name": "admin", "Password": "test"})
    call("POST", "/Startup/Complete")
    admin, admin_id = login("admin", "e2e")
    options = {"LibraryOptions": {"EnableInternetProviders": False, "PathInfos": [{"Path": "/media"}]}}
    call("POST", "/Library/VirtualFolders?name=Movies&collectionType=movies&refreshLibrary=true", options, admin)
    call("POST", "/Users/New", {"Name": "guest", "Password": "test"}, admin)

    plugins = {p["Name"]: p["Status"] for p in call("GET", "/Plugins", token=admin)[1]}
    check("plugin active", plugins.get("ImmichFrame Screensaver") == "Active", plugins)

    tv, _ = login("admin", TV)
    guest, _ = login("guest", TV)
    names = lambda token=tv, client=TV, q=SCREENSAVER: [i["Name"] for i in call("GET", q, token=token, client=client)[1]["Items"]]
    # The first scan can overlap Jellyfin's own startup scan and miss the movie, so ask again until it's there
    for attempt in range(6):
        end = time.time() + 5
        while names() != ["Real Movie"] and time.time() < end:
            time.sleep(0.3)
        if names() == ["Real Movie"]:
            break
        call("POST", "/Library/Refresh", token=admin)
    else:
        sys.exit("the test movie never showed up in the library")
    check("unconfigured: normal screensaver", True)

    config = {"Url": f"{MOCK}/?authsecret={SECRET}", "ShowCaption": True, "UserIds": []}
    setconf = lambda **kw: call("POST", f"/Plugins/{PLUGIN}/Configuration", {**config, **kw}, admin)
    setconf()
    check("no user ticked: normal screensaver", names() == ["Real Movie"], names())
    setconf(UserIds=[admin_id])

    status, result = call("GET", SCREENSAVER, token=tv, client=TV)
    items = result["Items"]
    check("ticked user gets photos, videos skipped", [i["Name"] for i in items] == ["12.08.2024 · Rome", "12.08.2024"], items)
    check("other user keeps movies", names(guest) == ["Real Movie"], names(guest))
    check("other client keeps movies", names(admin, "Jellyfin Web") == ["Real Movie"])
    check("other query keeps movies", names(q="/Items?includeItemTypes=Movie&recursive=true&sortBy=Random&limit=1") == ["Real Movie"])
    check("no login: 401", call("GET", SCREENSAVER, client=TV)[0] == 401)
    check("response has no secret, host or asset id", not any(s in json.dumps(result) for s in (SECRET, "18099", LANDSCAPE, PORTRAIT)))

    for kind, item in zip(("landscape", "portrait"), items):
        started = time.time()
        status, image = call("GET", f"/Items/{item['Id']}/Images/Backdrop?tag={item['BackdropImageTags'][0]}&imageIndex=0", client=TV)
        ok = status == 200 and image[:2] == b"\xff\xd8"
        check(f"{kind} photo is a JPEG ({len(image) // 1024} KB, {time.time() - started:.2f}s)", ok, status)
        if out := os.environ.get("E2E_OUT"):
            open(f"{out}/{kind}.jpg", "wb").write(image if ok else b"")
    check("raw asset id is not resolvable", call("GET", f"/Items/{LANDSCAPE}/Images/Backdrop", client=TV)[0] == 404)
    real = call("GET", "/Items?includeItemTypes=Movie&recursive=true", token=admin)[1]["Items"][0]["Id"]
    check("real movie image still works", call("GET", f"/Items/{real}/Images/Backdrop", client=TV)[0] == 200)

    setconf(UserIds=[admin_id], ShowCaption=False)
    check("caption off", names() == ["", ""], names())
    setconf(UserIds=[admin_id], Url=f"{MOCK}/?authsecret=wrong")
    check("wrong token: normal screensaver", names() == ["Real Movie"] and state["bad_auth"] > 0)
    setconf(UserIds=[admin_id], Url="not a url")
    check("broken URL: normal screensaver", names() == ["Real Movie"])
    setconf(UserIds=[admin_id])
    for mode in ("down", "empty"):
        state["mode"] = mode
        check(f"ImmichFrame {mode}: normal screensaver", names() == ["Real Movie"])
    state["mode"] = "ok"
    check("recovers", len(names()) == 2)


main()
