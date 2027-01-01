"""Execute the measured queue and scheduler changes with mock devices, without CUDA."""
from hashlib import sha256
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile

PATCH = "dc7374659483fd71ba8c5688a1bea4f33a9d2d4184363b553a7c264994557568"
PORT = "b4d98f170bca999e6f4595593abef71df0875f5f97d1e5b6ffbf4a7e7595829f"

TEST = r"""
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstring>
#include <deque>
#include <numeric>
#include <random>
#include <string>
#include <vector>

struct RcJob { int layer, id; };
struct Layer { int grp; };
void queues(std::mt19937& rng) {
    int issued = 0;
    for (int trial = 0; trial < 10000; ++trial) {
        int groups = 1 + rng() % 6, depth = trial % 6, next = 0;
        std::vector<Layer> L(40);
        for (auto& l : L) l.grp = rng() % groups;
        std::vector<RcJob> fly;
        std::deque<RcJob> queue, ref;
        std::vector<int> busy(groups);
        for (int step = 0; step < 1000; ++step) {
            // Completions can arrive out of order. At the end, drain every group.
            fly.erase(std::remove_if(fly.begin(), fly.end(), [&](auto) {
                return step >= 12 || rng()%3 == 0;
            }), fly.end());
            std::deque<RcJob> held;
            int added = step >= 12 ? 0 : rng() % 24;
            while (added--) held.push_back({int(rng()%40), next++});
            ref.insert(ref.end(), held.begin(), held.end());
            SELECT_WORK
            std::vector<int> used(groups);
            for (auto j : fly) ++used[L[j.layer].grp];
            // Independent FIFO oracle: remove only the first eligible job.
            auto eligible = [&](RcJob j) { return !depth || used[L[j.layer].grp] < depth; };
            for (auto j : held) {
                auto it = std::find_if(ref.begin(), ref.end(), eligible);
                assert(it != ref.end() && it->id == j.id && it->layer == j.layer);
                ref.erase(it);
                ++used[L[j.layer].grp];
                fly.push_back(j);
                ++issued;
            }
            assert(std::none_of(ref.begin(), ref.end(), eligible));
            assert(queue.size() == ref.size());
            for (size_t i = 0; i < ref.size(); ++i) assert(queue[i].id == ref[i].id);
            if (step >= 12 && ref.empty()) break;
        }
        assert(ref.empty() && queue.empty());
    }
    printf("FILL_QUEUE_OK 10000 schedules, %d jobs; depths 0..5, groups 1..6\n", issued);
}

struct Mock {
    int allowed, failure, calls = 0;
    bool can_draft_multi(const int* s, int n) { assert(n == 2); return allowed & (1 << (*s/2)); }
    bool draft_multi(const int* s, const int* y, int n, std::vector<std::vector<int>>& dd,
                     std::vector<std::vector<float>>& cc, std::string&, int needed) {
        assert(n == 2 && s[0] == 2*calls && s[1] == 2*calls+1);
        if (++calls == failure) return false;
        for (int j=0; j<n; ++j) {
            dd.emplace_back(needed, y[j]);
            cc.emplace_back(needed, float(s[j]));
        }
        return true;
    }
};
void scheduling(std::mt19937& rng) {
    int ok = 0, rejected = 0, cancelled = 0;
    const std::vector<int> dsv{0,1,2,3}, dys{273,88,539,24};
    for (int trial=0; trial<20000; ++trial) {
        std::vector<int> rooms(9,1), dix(9);
        std::iota(dix.begin(), dix.end(), 0);
        std::shuffle(dix.begin(), dix.end(), rng);
        for (int i=0; i<4; ++i) rooms[dix[i]] = 2 + rng()%3;
        std::vector<std::vector<int>> drafts(9);
        std::vector<std::vector<float>> confs(9);
        std::string err;
        int nd = trial%8 == 0 ? 3 : 4;
        bool failed = false, fallback = false, pairs = trial%11 != 0;
        Mock m{int(rng()%4), trial%13 == 0 ? 1 : trial%17 == 0 ? 2 : 0};
        if (false) {
        PAIR_BRANCH
            fallback = true;
        if (!pairs || nd != 4 || m.allowed != 3) {
            assert(fallback && !failed && m.calls == 0);
            ++rejected;
        } else if (m.failure) {
            assert(!fallback && failed && m.calls == m.failure);
            ++cancelled;
        } else {
            assert(!fallback && !failed && m.calls == 2);
            for (int i=0; i<9; ++i) {
                int dest = dix[i];
                if (i >= 4) assert(drafts[dest].empty() && confs[dest].empty());
                else {
                    int width = std::max(rooms[dest], rooms[dix[i^1]]) - 1;
                    assert(drafts[dest] == std::vector<int>(width, dys[i]));
                    assert(confs[dest] == std::vector<float>(width, float(i)));
                }
            }
            ++ok;
        }
    }
    assert(ok && rejected && cancelled);
    printf("PAIR_SCHEDULER_OK %d paired, %d fallback, %d cancelled\n",ok,rejected,cancelled);
}
constexpr int cudaMemcpyDeviceToDevice = 0;
struct Dev { float* ao; float* x; int st; };
void cudaMemcpy2DAsync(float* dst, size_t pitch, float* src, size_t stride, size_t bytes, int n, int, int) {
    for (int i=0; i<n; ++i) std::memcpy(dst+i*pitch/4, src+i*stride/4, bytes);
}
#define CK(call) call
void packing() {
    int cases = 0;
    for (int T=1; T<=8; ++T) for (int n=2; n*T<=16; ++n)
    for (int needed=0; needed<=T+1; ++needed) for (int members:{1,2}) for (bool mk:{false,true}) {
        const int D = 128;
        std::vector<int> hg(members);
        std::vector<float> x(n*T*D), y(x.size()+1, -1.f);
        std::iota(x.begin(), x.end(), 1.f);
        Dev e{y.data(), x.data(), 0};
        WIDTH
        int expect = (!mk && members == 1 && needed > 0 && needed < T) ? needed : T;
        assert(width == expect && rows == n*expect);
        if (width < T) {
            COPY_ROWS
            for (int i=0; i<n; ++i)
                for (int j=0; j<expect*D; ++j) assert(y[i*expect*D+j] == x[i*T*D+j]);
            assert(y[rows*D] == -1.f);
        }
        ++cases;
    }
    printf("PROJECT_ROWS_OK %d layouts\n",cases);
}
int main() {
    std::mt19937 rng(1214);
    queues(rng);
    scheduling(rng);
    packing();
}
"""


def test(patch):
    pin = sha256(patch).hexdigest()
    if not __debug__ or pin not in (PATCH, PORT):
        raise ValueError("This test only runs the reviewed extracts from the measured diff.")
    def extract(start, end):
        h, = [s for s in patch.decode().split("\n@@ -") if start in s]
        s = "\n".join(line[1:] for line in h.splitlines()[1:] if line.startswith((" ", "+")))
        i = s.index(start)
        return s[i:s.index(end, i)]
    code = TEST.replace("SELECT_WORK", extract("if (depth) {", "for (const RcJob& j : held)"))
    pair = "} else if (pairs && nd == 4"
    if pin == PORT:
        pair = "} else if (nd == 4 && m.window_streaming()"
        code = code.replace("struct Mock {", "struct Mock { bool stream = false; bool window_streaming() { return stream; }")
        code = code.replace("Mock m{int", "Mock m{pairs, int")
    code = code.replace("PAIR_BRANCH", extract(pair, "for (int j = 0; j < nd && !failed;"))
    code = code.replace("WIDTH", extract("const int width = !mk", "for (int m = (int) hg.size()"))
    code = code.replace("COPY_ROWS", extract("CK(cudaMemcpy2DAsync(e.ao, (size_t) width", "} else if"))
    base = None
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        exe = Path(tmp)/"check.exe"
        sp.run(["g++", "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror", "-x", "c++", "-", "-o", exe],
               input=code.encode(), check=True)
        sp.run([exe], check=True)


if __name__ == "__main__":
    diff = sp.check_output(["git","diff","--full-index","0ad1f3d24c201765f14a0946cff9b4547b2c0daf","bb91c149f92607d0ad6c8b0ee20827a5551eb16d"])
    test(diff)
