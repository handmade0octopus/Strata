"""Check the ordering options' startup errors on a CUDA build without weights."""
import os
from pathlib import Path
import struct
import subprocess as sp
import sys
import tempfile


def check(exe):
    if not __debug__:
        raise RuntimeError("Assertions are required")
    exe=Path(exe).resolve(strict=True)
    env={k:v for k,v in os.environ.items() if not k.startswith(("DS4_","STRATA_"))}
    env["CUDA_VISIBLE_DEVICES"]="0"
    lane="require asynchronous GGUF decode without peer experts or lane skipping"
    exact="requires DS4_IQ_Q8K=1, GCC x86-64 with AVX2/FMA/F16C and whole 256-value blocks"
    geometry="incomplete geometry"
    # Minimal metadata lets the loader reach the option checks. With them off
    # it must stop at the very next check, before loading a layer.
    with tempfile.TemporaryDirectory() as directory:
        root=Path(directory)
        (root/"tensors.txt").touch()
        (root/"engram.bin").write_bytes(b"DSE1"+struct.pack("<6i",0,0,1,0,0,0))
        cases=[
            ("no overrides",{},geometry),
            ("explicit defaults",dict(DS4_EXACT_LANE="0",DS4_PLAN_SUM="0"),geometry),
            ("missing Q8_K",dict(DS4_EXACT_LANE="1"),exact),
            ("skipped lane",dict(DS4_LANE_SKIP="1",DS4_PLAN_SUM="1"),lane),
            ("synchronous mode",dict(DS4_SYNC="1",DS4_EXACT_LANE="1"),lane),
            ("token path off",dict(DS4_MOE_TOKEN="0",DS4_PLAN_SUM="1"),lane),
            ("wrong block width",dict(DS4_IQ_Q8K="1",DS4_EXACT_LANE="1"),exact),
            ("other pack",dict(DS4_PLAN_SUM="1"),lane),
        ]
        if os.name=="nt":
            cases.append(("MSVC",dict(DS4_IQ_Q8K="1",DS4_EXACT_LANE="1"),exact))
        for name,flags,reason in cases:
            fmt="exl3" if name=="other pack" else "gguf"
            dim=511 if name=="wrong block width" else 512
            (root/"ds4.txt").write_text(f"format {fmt}\nhidden_size {dim}\nmoe_intermediate_size 256\n","utf8")
            p=sp.run([exe,"--pack",".","--serve","--vision","off"],cwd=root,input=b"QUIT\n",
                     capture_output=True,env=dict(env,**flags),timeout=10)
            assert p.returncode==1 and reason.encode() in p.stderr and b"READY" not in p.stdout, name
            print(name,"exit",p.returncode,reason)


if __name__=="__main__":
    check(sys.argv[1])
