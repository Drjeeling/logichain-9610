"""从本地运行的服务重新抓取四场景真实响应，刷新离线演示版数据包。

输出：assets/ppt/offline_data.json（含 nodes / scenarios / samples / runs / kb / images）
"""
import base64
import json
import mimetypes
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:8000"
ROOT = Path("/workspace/transport_agent")
OUT = ROOT / "assets/ppt/offline_data.json"
TMP = ROOT / "assets/ppt/offline_data.new.json"


def get(url, timeout=180):
    return json.load(urllib.request.urlopen(url, timeout=timeout))


def post(url, body, timeout=600):
    data = json.dumps(body, ensure_ascii=False).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=timeout))


def png_data_url(path: Path) -> str:
    raw = path.read_bytes()
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    return f"data:{mime};base64," + base64.b64encode(raw).decode("ascii")


def main():
    data = {}

    print("nodes ...", flush=True)
    data["nodes"] = get(BASE + "/api/nodes")

    print("scenarios ...", flush=True)
    sc = get(BASE + "/api/scenarios")
    data["scenarios"] = sc
    items = sc.get("scenarios", sc) if isinstance(sc, dict) else sc

    data["samples"] = {}
    data["runs"] = {}
    data["images"] = {}

    for item in items:
        sid = item["id"]
        json_rel = item["json"]
        print(f"[{sid}] sample {json_rel}", flush=True)
        doc = get(BASE + "/samples/" + urllib.parse.quote(json_rel), timeout=60)
        data["samples"][json_rel] = doc
        data["samples"][json_rel.split("/")[-1]] = doc

        print(f"[{sid}] dispatch ...", flush=True)
        body = {
            "query": item.get("query") or "帮我做9610出口申报",
            "month": item.get("month", 11),
            "interactive": False,
            "doc_fields": doc,
        }
        r = post(BASE + "/api/dispatch", body)
        r.pop("detail", None)
        data["runs"][sid] = {"query": body["query"], "recognized": doc, "dispatch": r}

        tier = ""
        for res in (r.get("results") or []):
            if res.get("agent") == "customs":
                tier = (res.get("data") or {}).get("tier") or ""
        risk = len(((data["runs"][sid]["dispatch"] or {}).get("results") or [{}])[0].get("risk_flags") or [])
        print(f"[{sid}] tier={tier}", flush=True)

        # 单据原图：目录下所有 png 转 data URL，key 用前端实际请求路径
        scen_dir = ROOT / "scenarios" / sid
        if scen_dir.is_dir():
            for png in scen_dir.glob("*.png"):
                key = f"/samples/{sid}/{png.name}"
                data["images"][key] = png_data_url(png)
            print(f"[{sid}] images: {len(list(scen_dir.glob('*.png')))}", flush=True)

    print("kb ask ...", flush=True)
    try:
        data["kb"] = {
            "9610 出口锂电池需要什么监管条件": post(
                BASE + "/api/kb/ask",
                {"question": "9610 出口锂电池需要什么监管条件", "top_k": 5},
            )
        }
    except Exception as exc:  # noqa: BLE001
        print("kb ask failed:", str(exc)[:120])
        data["kb"] = {}

    TMP.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    print("saved", TMP, len(json.dumps(data, ensure_ascii=False)) // 1024, "KB")


main()
