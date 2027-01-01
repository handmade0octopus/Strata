"""Validate DS4_TRACE for five 1,000-token v1 texts at width eight and compare picks."""
from hashlib import sha256
import json
from pathlib import Path
import struct


def routes(buf):
    pos = 0
    for _ in range(5):
        for tick in range(125):
            for il in range(40):
                layer, width = buf[pos:pos+2]
                pos += 2
                assert layer == il and width == (7 if tick == 124 else 8)
                for _ in range(width):
                    ids = struct.unpack_from("<6H", buf, pos)
                    assert max(ids) < 384 and len(set(ids)) == 6
                    yield ids
                    pos += 12
    assert pos == len(buf)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    digest, changes = {}, {}
    for a, b in (("mixed", "mixed2"), ("all", "all2"), ("mixed", "all"),
                 ("mixed", "all2"), ("mixed2", "all"), ("mixed2", "all2")):
        left, right = (Path(k + ".routes.bin").read_bytes() for k in (a, b))
        digest[a], digest[b] = sha256(left).hexdigest(), sha256(right).hexdigest()
        changes[a + "-" + b] = sum(x != y for x, y in zip(routes(left), routes(right), strict=True))
    print(json.dumps(dict(routes_per_start=199800, sha256=digest, different=changes), indent=2))
