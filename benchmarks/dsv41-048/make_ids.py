import hashlib, json
from pathlib import Path
from tokenizers import Tokenizer
tokenizer = Path("tokenizer.json")
assert hashlib.sha256(tokenizer.read_bytes()).hexdigest() == "c90dfa01249db1be4245780a052ede752e1361c612ac6d08e2bdada7d599476b"
t = Tokenizer.from_file(str(tokenizer))
docs = []
for name in ("code","docs","english","multilingual","agent"):
    text = Path("terminal/data/quant_quality/v1",name+".txt").read_text("utf8")
    docs.append(dict(name=name, ids=t.encode(text,add_special_tokens=False).ids[:1000]))
payload = json.dumps(docs,separators=(",",":")).encode()
assert hashlib.sha256(payload).hexdigest() == "3e8f808347f8db534ecf85243a56ff597c2ade37130b1fe0ad029067f523920b"
Path("ids.json").write_bytes(payload)
