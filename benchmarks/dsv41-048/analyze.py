import hashlib, json, math, sys
from pathlib import Path
sys.path.insert(0, str(Path("terminal/tools").resolve()))
import force_check as fc
import quant_quality as qq
docs = json.loads(Path("ids.json").read_bytes())
assert hashlib.sha256(Path("ids.json").read_bytes()).hexdigest() == "3e8f808347f8db534ecf85243a56ff597c2ade37130b1fe0ad029067f523920b"
arms, runs, heads = {}, {}, {}
for k in ("mixed","all","all2","mixed2"):
    p = k + ".tsv"
    lines = Path(p).read_bytes().splitlines()
    seg = json.loads(Path(p + ".seg.json").read_bytes())["segments"]
    assert len(docs) == len(seg) == 5 and len(lines) == 4995
    items = []
    for j,(s,d) in enumerate(zip(seg,docs)):
        assert s["name"] == d["name"] and len(d["ids"]) == 1000
        assert (s["first_line"],s["end_line"],s["n"]) == (j*999,(j+1)*999,999)
        items.append(dict(id=s["name"],ids=d["ids"],prompt_len=1,
                          first_line=s["first_line"],end_line=s["end_line"]))
    Path(p + ".meta.json").write_text(json.dumps(dict(items=items)))
    arms[k] = fc.load_arm(p)
    runs[k] = qq.read_run(p)
    assert set(arms[k]) == set(runs[k]) == {d["name"] for d in docs}
    for s,d in zip(seg,docs):
        name = s["name"]
        assert len(arms[k][name]) == len(runs[k][name]) == 999
        hits, nll = 0, 0.
        for j, target in enumerate(d["ids"][1:]):
            tgt, lp, top, best = runs[k][name][j]
            assert target == tgt and math.isfinite(lp) and lp <= best[0][1] <= 0
            assert top == best[0][0] and len({i for i,_ in best}) == 64
            assert all(0 <= i < 129280 and math.isfinite(x) for i,x in best)
            assert all(a[1] >= b[1] for a,b in zip(best,best[1:]))
            hits += top == tgt
            nll -= lp
        assert abs(math.log(s["ppl"]) - nll/999) < 0.000002
        assert abs(s["top1"] - hits/999) < 0.000001
    heads[k] = dict(hits=sum(not x[0] for v in arms[k].values() for x in v),
                    sha256=hashlib.sha256(Path(p).read_bytes()).hexdigest(),segments=seg)
gate = fc.gate_report([arms["mixed"],arms["mixed2"]],[arms["all"],arms["all2"]])
comparisons = {}
for a,b in (("mixed","mixed2"),("all","all2"),("mixed","all"),("mixed","all2"),("mixed2","all"),("mixed2","all2")):
    result = qq.compare(runs[a],runs[b])["all"]
    assert result["positions"] == 4995
    left,right = [Path(k+".tsv").read_bytes().splitlines() for k in (a,b)]
    result["matching_rows"] = sum(x == y for x,y in zip(left,right))
    comparisons[a+"-"+b] = result
print(json.dumps(dict(gate=gate,comparisons=comparisons,arms=heads), allow_nan=False))
