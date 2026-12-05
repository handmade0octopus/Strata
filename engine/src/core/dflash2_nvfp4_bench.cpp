// Native NVFP4 DFlash2 GEMM benchmark on Qwen4 shapes; all variants are checked against variant 1.
#include "strata/kernels/dflash2.hpp"

#include <cuda_runtime.h>

#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

int main(int argc, char** argv) {
    const int iters = argc > 1 ? std::atoi(argv[1]) : 40;
    struct Shape { const char* name; int n_in, n_out, mats; };
    const Shape shapes[] = {{"gate+up 2048->6144 x2", 2048, 6144, 2}, {"down 6144->2048", 6144, 2048, 1},
                            {"qkv 2048->(2048,256,256)", 2048, 2048, 3}, {"o 2048->2048", 2048, 2048, 1},
                            {"fc 10240->2048", 10240, 2048, 1}, {"kv 2048->256 x2", 2048, 256, 2},
                            {"akp 2048->512", 2048, 512, 1}};
    cudaEvent_t a, b;
    cudaEventCreate(&a); cudaEventCreate(&b);
    for (const Shape& sh : shapes) {
        std::vector<size_t> bytes(sh.mats);
        size_t per_set = 0;
        for (int i = 0; i < sh.mats; ++i) {
            const int rows = sh.mats == 3 && i > 0 ? 256 : sh.n_out;
            bytes[i] = (size_t) rows * sh.n_in * 18 / 32 + 4;
            per_set += bytes[i];
        }
        const int sets = (int) std::max<size_t>(2, ((size_t) 1 << 30) / per_set);
        std::vector<uint8_t*> w((size_t) sets * sh.mats);
        for (size_t k = 0; k < w.size(); ++k) {
            const int i = (int) (k % sh.mats);
            if (cudaMalloc((void**) &w[k], bytes[i]) != cudaSuccess) { std::fprintf(stderr, "alloc\n"); return 1; }
            cudaMemset(w[k], 0x11, bytes[i]);
            const float one = 1.0f;
            cudaMemcpy(w[k] + bytes[i] - 4, &one, 4, cudaMemcpyHostToDevice);
        }
        uint8_t* xq;
        float *xd, *y;
        cudaMalloc((void**) &xq, (size_t) sh.n_in * 8);
        cudaMalloc((void**) &xd, (size_t) sh.n_in / 32 * 8 * 4);
        cudaMalloc((void**) &y, (size_t) 8 * sh.n_out * 3 * 4);
        std::vector<int8_t> hx((size_t) sh.n_in * 8);
        uint32_t rs = 777u;
        for (auto& v : hx) { rs = rs * 1664525u + 1013904223u; v = (int8_t) (rs >> 20); }
        cudaMemcpy(xq, hx.data(), hx.size(), cudaMemcpyHostToDevice);
        std::vector<float> hs((size_t) sh.n_in / 32 * 8);
        for (auto& v : hs) { rs = rs * 1664525u + 1013904223u; v = 0.005f + 0.001f * (float) ((rs >> 20) % 16); }
        cudaMemcpy(xd, hs.data(), hs.size() * 4, cudaMemcpyHostToDevice);
        std::vector<float> yref;
        std::vector<int> vars = {1, 2};
        for (int v = 10; v <= 45; ++v) vars.push_back(v);
        for (int var : vars) {
            strata::kernels::df2_gemm_variant(var);
            const int ncols = 8;
            const size_t ny = (size_t) 8 * sh.n_out * sh.mats;
            {
                strata::kernels::Df2Mat m[3];
                for (int i = 0; i < sh.mats; ++i) {
                    const int rows = sh.mats == 3 && i > 0 ? 256 : sh.n_out;
                    m[i] = {w[(size_t) i], y + (size_t) i * 8 * sh.n_out, rows, false, true};
                }
                cudaMemset(y, 0, ny * 4);
                strata::kernels::df2_gemm(m, sh.mats, xq, xd, sh.n_in, ncols, nullptr);
                cudaDeviceSynchronize();
                std::vector<float> hy(ny);
                cudaMemcpy(hy.data(), y, ny * 4, cudaMemcpyDeviceToHost);
                if (var == 1) yref = hy;
                std::printf("nvfp4 %-30s variant %2d: %s  ", sh.name, var,
                            std::memcmp(hy.data(), yref.data(), ny * 4) == 0 ? "bitwise" : "DIFFERS");
            }
            cudaEventRecord(a);
            for (int it = 0; it < iters; ++it) {
                strata::kernels::Df2Mat m[3];
                for (int i = 0; i < sh.mats; ++i) {
                    const int rows = sh.mats == 3 && i > 0 ? 256 : sh.n_out;
                    m[i] = {w[(size_t) (it % sets) * sh.mats + i], y + (size_t) i * 8 * sh.n_out, rows, false, true};
                }
                strata::kernels::df2_gemm(m, sh.mats, xq, xd, sh.n_in, ncols, nullptr);
            }
            cudaEventRecord(b); cudaEventSynchronize(b);
            float ms; cudaEventElapsedTime(&ms, a, b);
            std::printf("%7.1f us  %6.1f GB/s\n", 1000.0 * ms / iters, per_set * iters / (ms / 1000.0) / 1e9);
        }
        for (auto p : w) cudaFree(p);
        cudaFree(xq); cudaFree(xd); cudaFree(y);
    }
    strata::kernels::df2_gemm_variant(0);
    return 0;
}
