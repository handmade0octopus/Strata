"""Host test for the mixed loader's format guard. No kernel or device emulation."""
from hashlib import sha256
from pathlib import Path
import subprocess as sp
import tempfile

BASE = "0ad1f3d24c201765f14a0946cff9b4547b2c0daf"
HEAD = "de7874126d45f0c20f2037f82fff18598cc3f337"


def source(revision, name, digest):
    blob = sp.check_output(["git", "show", revision + ":engine/src/dsv41/" + name])
    if sha256(blob).hexdigest() != digest:
        raise ValueError(name)
    return blob.decode()


def section(text, start, stop):
    i = text.index(start)
    return text[i:text.index(stop, i)]


def guard(revision, model_pin, header_pin):
    model = source(revision, "ds4_model.cu", model_pin)
    header = source(revision, "ds4_gguf.cuh", header_pin)
    switch = section(model, "l.lay.fmt = gg::kFmtMXFP4;", "l.blob = off;")
    return """
namespace gg {
namespace x3 { struct ExpertLayout { int K[3]; int fmt; }; }
std::string type_name(int i) { return std::to_string(i); }
namespace iq { using namespace types; }
""" + section(header, "constexpr int kFmtMXFP4", "\n") + "\n" + section(
        header, "constexpr int kTypeMXFP4", "\n") + "\n" + section(
        header, "inline int expert_type(", "/// Bytes of a row of k values") + """
}
bool accepts(int a, int b, int c) {
    struct { gg::x3::ExpertLayout lay; } l{{{a,b,c},0}};
    std::string P, err;
""" + switch + """
    return true;
}
"""


def main():
    ids = source(HEAD, "ds4_iq.cuh", "3fd57b9dbd2017f31770b72ce5049d225baed6df853042268f5eb391f7ad60c9")
    stock = guard(BASE, "88862ae4c4bf94599443aac4297e4a6d3637a84663cbaa64a56a0f2c51a87f34",
                  "b518a2e87a9d64fea58a62222f9551a7c3b1432415efe7abe45e2cd28827eba1")
    head = guard(HEAD, "3543fdfccac3fe65e5f2cd1f99f9fd5228bb5b2b3ea4501d712ff5a83a9bc069",
                 "465d1ce4d3273e5407cdf54dba12f453c161d8f1ba69c235151f19915597f96d")
    text = "#include <string>\n#include <cstdio>\nnamespace types {\n"
    text += section(ids, "constexpr int kQ5_K", "\n\n") + "\n}\nnamespace release {" + stock + "}\n"
    # Select only the extracted guard's preprocessor branches. Real builds
    # of the four targets are separate from this CPU test.
    for name, macro in [("cuda", ""), ("hip", "STRATA_USE_HIP"), ("metal", "STRATA_METAL"),
                        ("sycl", "STRATA_DS4_SYCL"), ("host", "")]:
        if name != "host":
            text += "#define __CUDACC__ 1\n"
        if macro:
            text += "#define " + macro + " 1\n"
        text += "namespace " + name + " {" + head + "}\n#undef __CUDACC__\n"
        if macro:
            text += "#undef " + macro + "\n"
    text += r"""
int main() {
    // This checks the format predicate after separate row and tensor validation.
    // 0 is the internal alias of type 39 (MXFP4).
    int changed = 0;
    for (int a=0; a<64; ++a) for (int b=0; b<64; ++b) for (int c=0; c<64; ++c) {
        bool before = release::accepts(a,b,c);
        if (before != hip::accepts(a,b,c) || before != sycl::accepts(a,b,c) ||
            before != metal::accepts(a,b,c) || before != host::accepts(a,b,c)) return 1;
        bool after = cuda::accepts(a,b,c);
        bool added = a == b && (a == 11 || a == 16 || a == 17 || a == 18 || a == 22)
                     && (c == 0 || c == 39);
        if (after != (before || added)) return 2;
        changed += before != after;
    }
    if (changed != 10) return 3;
    std::puts("MIXED_GUARD_OK 262144 triples; CUDA adds five pairs x two encodings; four other branches unchanged");
}
"""
    with tempfile.TemporaryDirectory() as tmp:
        cpp = Path(tmp, "guard.cpp")
        cpp.write_text(text)
        exe = cpp.with_suffix(".test")
        sp.run(["c++", "-std=c++17", "-O2", cpp, "-o", exe], check=True)
        sp.run([exe], check=True)


if __name__ == "__main__":
    main()
