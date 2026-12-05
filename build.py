import json, re, sys, pathlib

D = pathlib.Path(__file__).parent / "data"
TRI = {"乾": "111", "兑": "110", "离": "101", "震": "100", "巽": "011", "坎": "010", "艮": "001", "坤": "000"}  # bottom->top

def parse_gua():
    out = []
    for f in sorted(D.glob("g0*.txt")):
        cur = None
        for line in f.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            if line.startswith("@"):
                n, name, full, up, lo = line[1:].split("|")
                cur = {"n": int(n), "name": name, "full": full, "up": up, "lo": lo,
                       "bits": TRI[lo] + TRI[up], "yao": []}
                out.append(cur)
                continue
            k, _, rest = line.partition("|")
            if k == "爻":
                pos, t, x, b = rest.split("|")
                cur["yao"].append({"p": pos, "t": t, "x": x, "b": b})
            else:
                cur[{"概": "gai", "卦": "gua", "彖": "tuan", "象": "xiang", "释": "shi"}[k]] = rest
    out.sort(key=lambda g: g["n"])
    for g in out:
        a, rest = g["shi"].split("彖传：", 1)
        b, c = rest.split("大象：", 1)
        g["sg"], g["st"], g["sx"] = a.strip(), b.strip(), c.strip()
    assert [g["n"] for g in out] == list(range(1, 65)), [g["n"] for g in out]
    for g in out:
        assert len(g["yao"]) == (7 if g["n"] in (1, 2) else 6), g["name"]
        for k in ("gai", "gua", "tuan", "xiang", "shi"):
            assert g.get(k), (g["name"], k)
    return out

def parse_sections(fname):
    secs = []
    cur = chap = None
    for line in (D / fname).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("#"):
            parts = line[1:].split("|")
            cur = {"title": parts[0], "id": parts[1], "attach": parts[2] if len(parts) > 2 else None, "chapters": []}
            chap = {"title": None, "items": []}
            cur["chapters"].append(chap)
            secs.append(cur)
            continue
        k, _, rest = line.partition("|")
        if k == "章":
            if not chap["items"] and chap["title"] is None:
                cur["chapters"].pop()
            chap = {"title": rest, "items": []}
            cur["chapters"].append(chap)
        elif k == "原":
            chap["items"].append({"y": rest, "s": ""})
        elif k == "释":
            if chap["items"] and chap["items"][-1]["y"] and not chap["items"][-1]["s"]:
                chap["items"][-1]["s"] = rest
            else:
                chap["items"].append({"y": "", "s": rest})
    return secs

data = {
    "gua": parse_gua(),
    "intro": parse_sections("intro.txt")[0],
    "wenyan": parse_sections("wenyan.txt"),
    "zhuan": parse_sections("xici1.txt") + parse_sections("xici2.txt") + parse_sections("shuogua.txt")
             + parse_sections("xugua.txt") + parse_sections("zagua.txt"),
}
def load_dict(f):
    out={}
    for l in (pathlib.Path(__file__).parent/"dict"/f).read_text(encoding="utf-8").splitlines():
        l=l.strip()
        if not l: continue
        k,py,gl=l.split("|")
        out[k]=[py,gl]
    return out
data["zi"]={**load_dict("z2.txt"),**load_dict("z1.txt")}  # z1 周易用字；z2 资治通鉴补字
data["ci"]={**load_dict("ci2.txt"),**load_dict("ci.txt")}  # ci2 通鉴官名制度词
tpl = (pathlib.Path(__file__).parent / "template.html").read_text(encoding="utf-8")
html = tpl.replace("/*__DATA__*/null", json.dumps(data, ensure_ascii=False))
out = pathlib.Path(__file__).parent / "docs" / "index.html"
out.parent.mkdir(exist_ok=True)
out.write_text(html, encoding="utf-8")
(out.parent / ".nojekyll").write_text("", encoding="utf-8")
import shutil, hashlib
static = pathlib.Path(__file__).parent / "static"
for f in static.iterdir():
    shutil.copy(f, out.parent / f.name)
build_id = hashlib.sha1(html.encode("utf-8")).hexdigest()[:10]
sw = out.parent / "sw.js"
sw.write_text(sw.read_text(encoding="utf-8").replace("__BUILD__", build_id), encoding="utf-8")
chars = sum(len(re.sub(r"\s", "", p.read_text(encoding="utf-8"))) for p in D.glob("*.txt"))
print("ok", out, len(html), "bytes;", chars, "chars of text")


# ---- 资治通鉴：白话编译 ----
TJ = pathlib.Path(__file__).parent / "docs" / "tongjian"
BH = pathlib.Path(__file__).parent / "tongjian" / "baihua"
if TJ.exists():
    idx = json.loads((TJ / "index.json").read_text(encoding="utf-8"))
    (TJ / "bh").mkdir(exist_ok=True)
    done = []
    for it in idx:
        f = BH / f"{it['n']:03d}.txt"
        out_bh = TJ / "bh" / f"{it['n']:03d}.json"
        if f.exists():
            m = {}
            for line in f.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line or line.startswith("#"): continue
                if line.startswith("@lun"):
                    a, b = line.split()[1].split("-")
                    m.setdefault("_lun", []).append([int(a), int(b)]); continue
                k, _, v = line.partition("|")
                k = int(k)
                assert 0 <= k < it["np"], (f.name, k)
                m[str(k)] = v.strip()
            out_bh.write_text(json.dumps(m, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            it["bh"] = 1; done.append(it["n"])
        else:
            it.pop("bh", None)
            if out_bh.exists(): out_bh.unlink()
    (TJ / "index.json").write_text(json.dumps(idx, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("tongjian baihua:", done)
