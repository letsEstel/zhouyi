import re, html, json, glob, sys, pathlib
src = pathlib.Path(sys.argv[1]); out = pathlib.Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
CN = "零一二三四五六七八九"
def cn2int(s):
    s = s.replace("百", "百").strip()
    n = 0; cur = 0
    for ch in s:
        if ch in CN: cur = CN.index(ch)
        elif ch == "十": n += (cur or 1) * 10; cur = 0
        elif ch == "百": n += cur * 100; cur = 0
    return n + cur
FIX = [("干、坤", "乾、坤"), ("干坤", "乾坤"), ("着雍", "著雍"), ("汉记", "汉纪")]
def clean(s):
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s)
    s = re.sub(r"\s+", "", s)
    for a, b in FIX: s = s.replace(a, b)
    return s
index = []
total_main = total_note = 0
for f in sorted(src.glob("text*.html")):
    t = f.read_text(encoding="utf-8")
    m = re.search(r"<h3>(.*?)</h3>", t)
    if not m or not m.group(1).startswith("卷第"): continue
    title = clean(m.group(1))
    mm = re.match(r"卷第(.+?)【(.+?)】(.*)", title)
    juan = cn2int(mm.group(1)); ji = mm.group(2); span = mm.group(3)
    body, _, foot = t.partition('<hr class="footnote"/>')
    notes = {}
    for a in re.finditer(r'<aside epub:type="footnote" id="note_(\d+)"[^>]*>(.*?)</aside>', foot, re.S):
        txt = re.sub(r'^\s*\d+\s*', '', a.group(2).strip())
        txt = re.sub(r'<a href="#noteref_\d+">注\d+：</a>', '', txt)
        notes[a.group(1)] = clean(txt)
    paras = []
    for p in re.finditer(r"<p>(.*?)</p>", body, re.S):
        raw = p.group(1)
        segs = []
        pos = 0
        for r in re.finditer(r'<a epub:type="noteref" href="#note_(\d+)"[^>]*>.*?</a>', raw, re.S):
            segs.append(clean(raw[pos:r.start()])); segs.append(int(r.group(1))); pos = r.end()
        segs.append(clean(raw[pos:]))
        # merge: list of [text, noteid, text, noteid, ..., text]; notes renumbered later
        txt = "".join(x for x in segs if isinstance(x, str))
        if not txt and not any(isinstance(x, int) for x in segs): continue
        paras.append(segs)
    # renumber notes within juan from 1
    used = []; ren = {}
    for segs in paras:
        for x in segs:
            if isinstance(x, int) and x not in ren: ren[x] = len(ren) + 1; used.append(x)
    P = []
    for segs in paras:
        P.append([ren[x] if isinstance(x, int) else x for x in segs if x != ""])
    N = [notes.get(str(x), "") for x in used]
    # 修复：注文中“〔…〕”被截断，后半截漏入紧随其后的正文；移回注中
    for segs in P:
        for j in range(1, len(segs)):
            x = segs[j]; prev = segs[j-1]
            if isinstance(x, str) and isinstance(prev, int) and "〕" in x:
                note = N[prev-1]
                if True:
                    k = x.rindex("〕")
                    N[prev-1] = note + x[:k+1]
                    segs[j] = x[k+1:]
        segs[:] = [y for y in segs if y != ""]
    # 个别跨注号的漏文，逐条修正
    for segs in P:
        for j, x in enumerate(segs):
            if isinstance(x, str) and x == "之雌雄不可别者，以翼" and j and isinstance(segs[j-1], int):
                N[segs[j-1]-1] += x; segs[j] = ""
        segs[:] = [y for y in segs if y != ""]
    # 整段都是漏出的注文（段首即“…〕”）：并回上一段最后一个注
    last_note = None
    for segs in P:
        if segs and isinstance(segs[0], str) and "〕" in segs[0] and last_note:
            k = segs[0].rindex("〕")
            N[last_note-1] += segs[0][:k+1]
            segs[0] = segs[0][k+1:]
            segs[:] = [y for y in segs if y != ""]
        for y in segs:
            if isinstance(y, int): last_note = y
    P = [segs for segs in P if segs]
    main = sum(len(x) for segs in P for x in segs if isinstance(x, str))
    total_main += main; total_note += sum(map(len, N))
    # classify short paragraphs that are reign/year headers
    kinds = []
    for segs in P:
        s = "".join(x for x in segs if isinstance(x, str))
        if re.fullmatch(r"[^，。；：、“”！？]{0,12}(元年|[一二三四五六七八九十]+年)", s) or re.fullmatch(r"[^，。；：、“”]{1,8}(王|帝|皇帝|太后|公)", s) and len(s) <= 8:
            kinds.append("h")
        elif s.startswith("臣光曰") or re.match(r"^(太史公曰|班固曰|荀悦曰|扬子|孙盛曰|习凿齿曰|裴子野曰|沈约曰|苏轼|司马迁曰)", s):
            kinds.append("c")
        else:
            kinds.append("p")
    data = {"n": juan, "ji": ji, "span": span, "title": title, "p": P, "k": kinds, "notes": N}
    (out / f"{juan:03d}.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    index.append({"n": juan, "ji": ji, "span": span, "chars": main, "np": len(P)})
index.sort(key=lambda x: x["n"])
(out / "index.json").write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print(len(index), "juan; main chars", total_main, "note chars", total_note)
print([i["n"] for i in index][:5], [i["n"] for i in index][-3:], sorted(set(range(1,295))-set(i["n"] for i in index)))
