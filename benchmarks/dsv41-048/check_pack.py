"""Exercise the packed Q8_0 loader with synthetic weights and a real CUDA device."""
from hashlib import sha256
import os
from pathlib import Path
import subprocess as sp
import tempfile

HEAD = "95218fe3d76d367be0ad5edf538e6947999fc4e3"
PIN = "055f9173ec5c3d21591bd53a1c87bc9664a00ca2ac53093e807260453b2fb13e"
CODE = r"""
#include <cuda_runtime.h>
#include <array>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <string>
#include <vector>
#define CK(call) do { auto status = (call); assert(status == cudaSuccess); } while(0)
constexpr size_t stride_bytes = 1024 * (4096 / 32 * 34);
ALIGN
namespace gg {
constexpr int kQ8Bytes = 34, kFmtQ8_0 = 3, kFmtBF16 = 1;
inline size_t q8_row_bytes(int64_t k) { return (size_t)(k/32)*kQ8Bytes; }
}
namespace x3 { struct Mat { int fmt, n, k, ld; uint8_t *raw; }; }
struct Dev {
    int id = 0;
    cudaStream_t st;
    size_t weights = 0, scratch = 0;
    std::vector<void*> allocs;
    Dev() { CK(cudaStreamCreateWithFlags(&st,cudaStreamNonBlocking)); }
    ~Dev() {
        for (auto p: allocs) { CK(cudaFree(p)); }
        CK(cudaStreamDestroy(st));
    }
};
struct Layer {
    int og0 = 3, ogn = 8, nm = 1, il = 5;
    bool mtp = false;
    x3::Mat wo_a[16]{};
};
TENSOR
struct Pack {
    std::map<std::string,Tensor> data;
    int fail = -1;
    Pack() {
        for(int i=0; i<8; ++i) {
            auto& t = data["slice."+std::to_string(3+i)+".weight"];
            t.dtype="Q8_0"; t.file=i; t.shape={1024,4096}; t.bytes=stride_bytes;
        }
    }
    const Tensor* get(const std::string& k) const {
        auto it=data.find(k);
        return it==data.end() ? nullptr : &it->second;
    }
    static uint8_t pattern(int i,size_t j) { return uint8_t(23*i + j*7 + (j>>9)); }
    bool read(const Tensor& t,uint8_t* out) {
        if (t.file==fail) return false;
        for(size_t j=0;j<t.bytes;j++) out[j]=pattern(t.file,j);
        return true;
    }
};
// Inject errors into just the large request. All successful allocations, zeroing
// and transfers go through CUDA. No need to exhaust or fragment device memory.
struct Loader {
    Pack pk;
    int flag=1, big=0, small=0;
    cudaError_t inject=cudaSuccess, pending=cudaSuccess;
    int env_tri(const char* k) { assert(std::string(k)=="DS4_PACK_WOA"); return flag; }
    cudaError_t cudaMalloc(void** ptr,size_t bytes) {
        if (bytes==8*stride_bytes) {
            ++big;
            if (inject!=cudaSuccess) return pending=inject;
        } else {
            ++small;
        }
        return ::cudaMalloc(ptr,bytes);
    }
    cudaError_t cudaGetLastError() {
        if (pending==cudaSuccess) return ::cudaGetLastError();
        auto rc=pending; pending=cudaSuccess; return rc;
    }
    int gg_type_of(const std::string&) { std::abort(); }
    bool mat_gg(...) { std::abort(); }
    ALLOC
    DENSE
    MAT
        err = "unsupported synthetic fixture";
        return false;
    }
    PACKED
};
int main() {
    CK(cudaSetDevice(0));
    cudaDeviceProp p{};
    CK(cudaGetDeviceProperties(&p,0));
    std::printf("CUDA0: %s\n",p.name);
    size_t checked=0;
    for (int i=0;i<10;i++) {
        Loader x;
        Dev d;
        Layer l;
        std::string err;
        switch(i) {
            case 0: break;
            case 1: x.flag=-1; break;
            case 2: x.flag=0; break;
            case 3: l.nm=2; break;
            case 4: l.mtp=true; break;
            case 5: l.ogn=7; break;
            case 6: x.inject=cudaErrorMemoryAllocation; break;
            case 7: x.inject=cudaErrorInvalidValue; break;
            case 8: x.pk.fail=4; break;
            case 9: x.pk.data.at("slice.3.weight").bytes--; break;
        }
        const bool ok=x.load_wo_a(d,l,"slice.",err);
        assert(ok==(i<7) && ok==err.empty() && d.scratch==0);
        assert(x.big==int(i==0 || (i>=6 && i<=8)));
        assert(x.small==((i>=1 && i<=6) ? l.ogn : 0));
        assert(d.allocs.size()==x.small+size_t(i==0 || i==8));
        assert(d.weights==stride_bytes*(ok ? l.ogn : (i==8 ? 8 : 0)));
        assert(x.pending==cudaSuccess);
        if (!ok) continue;
        std::vector<uint8_t> copy(stride_bytes);
        for(int k=0;k<l.ogn;k++) {
            auto& m=l.wo_a[k];
            assert(m.fmt==gg::kFmtQ8_0 && m.k==4096 && m.n==1024 && m.ld==4352);
            assert(uintptr_t(m.raw)%256==0);
            assert(m.raw==(i==0 ? (uint8_t*)d.allocs[0]+k*stride_bytes : (uint8_t*)d.allocs[k]));
            CK(cudaMemcpy(copy.data(),m.raw,copy.size(),cudaMemcpyDeviceToHost));
            for(size_t j=0;j<copy.size();j++) assert(copy[j]==Pack::pattern(k,j));
            checked+=copy.size();
        }
        CK(::cudaGetLastError());
    }
    assert(checked==55*stride_bytes);
    std::printf("PACK_OK 10 cases, %zu bytes checked; injected OOM fallback 8 allocations\n",checked);
}
"""


def source(blob):
    if not __debug__ or sha256(blob).hexdigest()!=PIN:
        raise ValueError("Expected the reviewed packed loader")
    s=blob.decode()
    def take(start,stop):
        i=s.index(start)
        return s[i:s.index(stop,i)]
    return (CODE.replace("ALIGN",take("size_t align256(size_t n)","\n"))
            .replace("TENSOR",take("struct Tensor {","struct Pack {"))
            .replace("ALLOC",take("template <class T>\n    bool dalloc(","    static Layer& member"))
            .replace("DENSE",take("bool mat_bf16(","    // a Q8_0 tensor's values as F32"))
            .replace("MAT",take("bool mat(Dev& d,","        const Tensor* tr = pk.get(pre + \".trellis\")"))
            .replace("PACKED",take("bool load_wo_a(","    bool load_dense(")))


def test(blob, arch="native"):
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)
        (path/"load.cu").write_bytes(source(blob).encode())
        exe=path/"check.exe"
        sp.run(["nvcc","-std=c++17","-O2","-arch="+arch,"load.cu","-o",exe],cwd=path,check=True)
        sp.run([exe],cwd=path,check=True,env=dict(os.environ,CUDA_VISIBLE_DEVICES="0"))


if __name__=="__main__":
    test(sp.check_output(["git","show",HEAD+":engine/src/dsv41/ds4_model.cu"]))
