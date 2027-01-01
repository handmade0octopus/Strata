import hashlib
import subprocess, sys, time
from tokenizers import Tokenizer
tok = Tokenizer.from_file("tokenizer.json")
def enc(s):
    return tok.encode(s, add_special_tokens=False).ids
def wrap(s):
    return [0,128803] + enc(s) + [128804,128822]
py = "a Python streaming statistics package for engine temperatures, including Welford variance"
cpp = "a C++17 bounded queue with a single producer and a single consumer for telemetry"
tasks = ["a Go command line parser that merges files of time-stamped engine readings",
         "a JavaScript plot of a telemetry stream with adjustable sampling intervals",
         "a Python state machine for debouncing an intermittent coolant warning", py]
def query(i, task):
    return (f"For telemetry bench {i + 1}, design and implement {task}. "
            "Give a complete, well explained implementation, examples, a detailed test suite and an explanation "
            "of complexity and corner cases. Write at least 1200 words.")
def writers(n):
    return [wrap(f"{800+n*20+i} Independent telemetry project {i+1}, task 5. "
                 f"Implement {tasks[i]}. Write a detailed tutorial with at least "
                 "5000 words. Include complete source code, worked examples, 40 individually explained tests, "
                 "expected outputs, failure modes, complexity and performance. Begin with the implementation.")
            for i in range(n)]
def lookup(i, size, positions):
    data = [0,128803] + enc("Remember the ALPHA and BRAVO codes.\n")
    fill = enc("sensor=air load=86 temperature=74 rpm=2570 status=normal\n") * 1024
    for pos, tag, code in zip(positions, ("ALPHA","BRAVO"), (613057+i*293,845209-i*391)):
        data += fill[:pos-len(data)]
        data += enc(f"\nINSPECTION NOTE: The {tag} inspection code is {code}.\n")
    end = enc("\nWrite the ALPHA and BRAVO codes in order as two six-digit numbers. Then "
              + query(i, [py,cpp][i])) + [128804,128822]
    return data + fill[:size-len(data)-len(end)] + end
solo, four = writers(1), writers(4)
batches = [(24,[wrap(query(9,cpp))],""), (32,[lookup(0,4096,(620,3250))],""),
           (192,solo,""), (96,four,""), (48,solo,"spec=0"), (48,solo,"spec=1"),
           (48,solo,"spec=0"), (192,solo,""), (96,four,""),
           (32,[lookup(1,12288,(820,11030))],"")]
def replay(proc):
    def read():
        fields = proc.stdout.readline().split()
        if not fields or fields[0] in ("END","ERR"):
            raise RuntimeError("engine stopped or rejected request")
        return fields
    while read()[0] != "READY":
        pass
    rid = 1
    print("first_rid ttft_s pp_tok_s decode_tok_s wall_s")
    for cap, prompts, opt in batches:
        lines = [f"GEN {cap} rid={rid+j} temperature=0 {opt} " + ",".join(map(str,p)) + "\n"
                 for j,p in enumerate(prompts)]
        times = {rid+j: [] for j in range(len(lines))}
        ids = {j: [] for j in times}
        ms = {}
        start = time.monotonic()
        proc.stdin.write("".join(lines))
        proc.stdin.flush()
        while len(ms) < len(lines):
            s = read()
            elapsed = time.monotonic() - start
            if s[0] == "T":
                times[int(s[1])].append(elapsed)
                ids[int(s[1])].append(int(s[2]))
            elif s[0] == "DONE":
                j = int(s[1])
                assert int(s[2]) == cap == len(times[j]) and int(s[9]) == 0
                ms[j] = float(s[4])
        left = max(t[0] for t in times.values())
        right = min(t[-1] for t in times.values())
        count = sum(left < x <= right for t in times.values() for x in t)
        pp = sum(map(len,prompts))*1000/sum(ms.values())
        print(rid, left, pp, count/(right-left), elapsed, flush=True)
        for j, seq in ids.items():
            assert len(seq) == cap
            print("hash", j, *(hashlib.sha256(str(x).encode()).hexdigest()
                               for x in (seq, seq[:48])), file=sys.stderr)
        rid += len(lines)
with subprocess.Popen(sys.argv[1:], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as p:
    try:
        replay(p)
        p.stdin.write("QUIT\n")
        p.stdin.flush()
        if p.wait(timeout=90):
            raise RuntimeError("nonzero engine exit")
    finally:
        if p.poll() is None:
            p.kill()
