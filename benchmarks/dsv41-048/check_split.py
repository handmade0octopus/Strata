"""Compare the two measured placement loops on a CPU. No CUDA or model needed."""
from hashlib import sha256
from pathlib import Path
import subprocess as sp
import sys
import tempfile

CODE = r"""
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdio>
#include <random>
#include <tuple>
#include <vector>

struct Case {
    int NL, yl_sp;
    std::vector<double> pe, pd;
    double cap[2];
    int flag;
    int env_tri(const char *) const { return flag; }
    double cost(int gi, int a, int b) const {
        return std::max(0., pe[b]-pe[a] - (cap[gi]-(pd[b]-pd[a])));
    }
    double cost_yoco(int gi, int a, int b) const {
        const double exp = pe[b]-pe[a];
        const double frac = std::min(1., std::max(0., cap[gi]-(pd[b]-pd[a])) / exp);
        const double work = gi==0 ? b : yl_sp-a + .02*(NL-yl_sp);
        const double weights = gi==0 ? exp : pe[yl_sp]-pe[a]+.02*(pe[NL]-pe[yl_sp]);
        return (1.-frac)*weights + 8.*std::max(pe[NL],pd[NL])/NL*work;
    }
    int old() const {
        std::vector<std::vector<int>> cut(2, std::vector<int>(NL+1));
        OLD_LOOP
        return best_a;
    }
    int updated() const {
        std::vector<std::vector<int>> cut(2, std::vector<int>(NL+1));
        NEW_LOOP
        return best_a;
    }
};

int main() {
    std::mt19937 rng(1214);
    int retained=0, changed=0;
    for (int test=0; test<10000; ++test) {
        Case x{};
        x.NL = 2 + rng()%79;
        x.yl_sp = 1 + rng()%(x.NL-1);
        x.pe={0}; x.pd={0};
        for (int i=0;i<x.NL;++i) {
            x.pe.push_back(x.pe.back()+100+rng()%100);
            x.pd.push_back(x.pd.back()+1+rng()%10);
        }
        for (double& cap:x.cap) cap = test%5==0 ? 20000 : rng()%(x.NL*160);
        int orig=x.old();
        for (int f:{-1,0}) { x.flag=f; assert(x.updated()==orig); }
        x.flag=1;
        int got=x.updated();
        assert(1<=got && got<=x.yl_sp);
        auto rank=[&](int a) {
            return std::make_tuple(std::max(x.cost(0,0,a),x.cost(1,a,x.NL)),
                                   std::max(x.cost_yoco(0,0,a),x.cost_yoco(1,a,x.NL)),a);
        };
        for (int a=1; a<=x.yl_sp; ++a) assert(rank(got)<=rank(a));
        if (test%5==0) assert(got==orig);
        (got==orig ? retained : changed)++;
    }
    assert(changed && retained);
    std::printf("SPLIT_LOOP_OK 10000 layouts; 20000 unchanged default/off; opt-in retained %d, changed %d\n",retained,changed);
}
"""


def check(patch):
    assert __debug__ and sha256(patch).hexdigest() in (
        "da61024e130858fa2d1c144f8979221b3f1084dea988d247c268db650ede386a",
        "db3c2065b8554933f2ee9a7d2b884c3d8ffe01eb67dfdc1799812bcf051afba0")
    # The complete loop is inside a single diff hunk. The mixed loader fix
    # changed neither this loop nor its inputs in the source.
    hunk, = [h for h in patch.decode().split("\n@@ -") if "const bool decode_split =" in h]
    def loop(sign, start):
        text = "\n".join(s[1:] for s in hunk.splitlines()[1:] if s.startswith((" ",sign)))
        a = text.index(start)
        return text[a:text.index("cut[1][(size_t) NL] = best_a;",a)]
    code = CODE.replace("OLD_LOOP",loop("-","double best_y = 1e300;")).replace(
        "NEW_LOOP",loop("+","const bool decode_split = env_tri("))
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp)/"test.exe"
        sp.run(["g++","-std=c++17","-O2","-Wall","-Wextra","-Werror","-x","c++","-","-o",exe],
               input=code.encode(),check=True)
        sp.run([exe],check=True)


if __name__ == "__main__":
    diff = sp.check_output(["git","diff","--full-index","0ad1f3d24c201765f14a0946cff9b4547b2c0daf","88e3e9519272194f9ee7b190fa9b93dc18d089e4"])
    check(diff)
