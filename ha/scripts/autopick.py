# singbox-autopick：按真实页面耗时给 Clash 策略组换节点
# 依赖环境变量 CLASH_SECRET（clash_api secret）；容器需 --network host 才能访问 127.0.0.1:20123
# 注意：SG/JP/US 与 GROUPS 里的节点名必须与 config.json 中 outbound 的 tag 完全一致
import json, os, urllib.request, urllib.parse, time

API = "http://127.0.0.1:20123"
S = os.environ.get("CLASH_SECRET", "CHANGE_ME_CLASH_API_SECRET")
SG = ["新加坡-优化3", "新加坡-优化-GPT", "新加坡-优化2-GPT"]
JP = ["日本-优化", "日本-优化2", "日本-优化3"]
US = ["美国LA-优化-GPT", "美国LA-优化2-GPT"]
UP = SG + JP + US
GROUPS = {
    "MuseAI": ("https://muse.ai/", SG + JP),
    "YouTube": ("https://www.youtube.com/", SG + JP),
    "AI": ("https://chatgpt.com/", UP),
    "流媒体": ("https://www.netflix.com/", UP),
    "Emby": (None, SG + JP + US),
    "游戏": (None, ["香港-优化", "香港-优化2", "香港-优化3", "日本-优化", "日本-优化2", "日本-优化3", "台湾-优化2-GPT"]),
}
GST = "https://www.gstatic.com/generate_204"


def api(path, method="GET", data=None):
    last = None
    for _ in range(3):
        try:
            r = urllib.request.Request(API + path, method=method, data=data,
                headers={"Authorization": "Bearer " + S, "Content-Type": "application/json"})
            return json.loads(urllib.request.urlopen(r, timeout=25).read() or b"{}")
        except Exception as e:
            last = e
            time.sleep(8)
    raise last


def delay(node, url, timeout=6000):
    q = urllib.parse.urlencode({"url": url, "timeout": str(timeout)})
    try:
        return int(api("/proxies/" + urllib.parse.quote(node) + "/delay?" + q).get("delay", 99999))
    except Exception:
        return 99999


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


while True:
    for g, (url, pool) in GROUPS.items():
        u = url or GST
        try:
            cur = api("/proxies/" + urllib.parse.quote(g))["now"]
        except Exception as e:
            log("skip", g, repr(e)); continue
        if cur not in pool:
            pool = [cur] + pool
        cd = delay(cur, u)
        best, bd = cur, cd
        for n in pool:
            if n == cur:
                continue
            d = delay(n, u)
            if d < bd:
                best, bd = n, d
        if best != cur and bd < cd * 0.8:
            try:
                api("/proxies/" + urllib.parse.quote(g), "PUT", json.dumps({"name": best}).encode())
                log("switch", g, cur, cd, "->", best, bd)
            except Exception as e:
                log("switch-fail", g, repr(e))
        else:
            log("keep", g, cur, cd, "best", best, bd)
    time.sleep(150)