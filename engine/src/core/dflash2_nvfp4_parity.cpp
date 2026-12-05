// Native NVFP4 DFlash2 GEMM parity: random source FP4 codes/scales, tiled on device,
// against an independent row-major CPU decode. No model or third-party files needed.
#include "strata/kernels/dflash2.hpp"

#include <cuda_runtime.h>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <random>
#include <vector>

namespace {

const int kE2m1x2[16] = {0, 1, 2, 3, 4, 6, 8, 12, 0, -1, -2, -3, -4, -6, -8, -12};

double scale_half(uint8_t v) {
    if (v == 0 || v == 0x7f || v == 0xff) return 0.0;
    const int exp = (v >> 3) & 15, man = v & 7;
    if (exp == 0) return std::ldexp((double) man, -10);
    return std::ldexp((double) (8 + man), exp - 11);
}

struct Case { int n_in; std::vector<int> n_out; };

}  // namespace

int main() {
    std::mt19937 rng(20261205);
    const Case cases[] = {{512, {64}}, {2048, {64, 32}}, {2048, {2048, 256, 256}}, {6144, {128}}, {10240, {128}}, {2048, {16}}, {512, {4096}}};
    int bad = 0, total = 0;
    for (const Case& cs : cases) {
        const int n_in = cs.n_in, nb = n_in / 32, nm = (int) cs.n_out.size();
        std::vector<std::vector<uint8_t>> source(nm);
        std::vector<float> multipliers(nm);
        std::vector<uint8_t*> dev_w(nm);
        std::vector<float*> dev_y(nm);
        for (int m = 0; m < nm; ++m) {
            const int n_out = cs.n_out[m];
            const size_t qbytes = (size_t) n_out * n_in / 2, sbytes = (size_t) n_out * n_in / 16;
            source[m].resize(qbytes + sbytes + 4);
            for (size_t i = 0; i < qbytes; ++i) source[m][i] = (uint8_t) rng();
            for (size_t i = 0; i < sbytes; ++i) source[m][qbytes + i] = (uint8_t) (0x20 + (rng() % 0x20));
            if (sbytes >= 12) {
                const uint8_t special[] = {0, 1, 2, 0x38, 0x40, 0x7f, 0x70, 0x78, 0x7e, 0x80, 0xf0, 0xfe};
                for (int i = 0; i < 12; ++i) source[m][qbytes + i] = special[i];
            }
            multipliers[m] = 0.001f + 0.0001f * (float) (m + 1);
            std::memcpy(source[m].data() + qbytes + sbytes, &multipliers[m], 4);
            uint8_t* tmp;
            cudaMalloc((void**) &tmp, source[m].size());
            cudaMemcpy(tmp, source[m].data(), source[m].size(), cudaMemcpyHostToDevice);
            cudaMalloc((void**) &dev_w[m], source[m].size());
            strata::kernels::df2_nvfp4_tile(tmp, dev_w[m], dev_w[m] + qbytes, n_in, (int64_t) n_out * nb, nullptr);
            cudaMemcpy(dev_w[m] + qbytes + sbytes, source[m].data() + qbytes + sbytes, 4, cudaMemcpyHostToDevice);
            if (cudaDeviceSynchronize() != cudaSuccess) { std::fprintf(stderr, "tile failed\n"); return 1; }
            cudaFree(tmp);
            cudaMalloc((void**) &dev_y[m], (size_t) 8 * n_out * 4);
        }
        std::vector<float> x((size_t) 8 * n_in);
        std::normal_distribution<float> nd(0.0f, 0.4f);
        for (float& v : x) v = nd(rng);
        float* dx;
        int8_t* dxq;
        float* dxd;
        cudaMalloc((void**) &dx, x.size() * 4);
        cudaMalloc((void**) &dxq, (size_t) 8 * n_in + 4096);
        cudaMalloc((void**) &dxd, (size_t) 8 * nb * 4 + 64);
        cudaMemcpy(dx, x.data(), x.size() * 4, cudaMemcpyHostToDevice);
        strata::kernels::df2_quant_rows(dx, n_in, 8, dxq, dxd, nullptr);
        cudaDeviceSynchronize();
        std::vector<int8_t> xq((size_t) 8 * n_in);
        std::vector<float> xd((size_t) 8 * nb);
        cudaMemcpy(xq.data(), dxq, xq.size(), cudaMemcpyDeviceToHost);
        cudaMemcpy(xd.data(), dxd, xd.size() * 4, cudaMemcpyDeviceToHost);
        for (int ncols : {1, 2, 3, 5, 8}) {
            strata::kernels::Df2Mat mats[3];
            for (int m = 0; m < nm; ++m) mats[m] = strata::kernels::Df2Mat{dev_w[m], dev_y[m], cs.n_out[m], false, true};
            strata::kernels::df2_gemm(mats, nm, dxq, dxd, n_in, ncols, nullptr);
            if (cudaDeviceSynchronize() != cudaSuccess) { std::fprintf(stderr, "gemm failed\n"); return 1; }
            double worst = 0, big = 0;
            for (int m = 0; m < nm; ++m) {
                const int n_out = cs.n_out[m];
                const size_t qbytes = (size_t) n_out * n_in / 2;
                std::vector<float> y((size_t) 8 * n_out);
                cudaMemcpy(y.data(), dev_y[m], y.size() * 4, cudaMemcpyDeviceToHost);
                for (int c = 0; c < ncols; ++c)
                    for (int r = 0; r < n_out; ++r) {
                        double ref = 0;
                        for (int h = 0; h < n_in / 16; ++h) {
                            long isum = 0;
                            for (int i = 0; i < 16; ++i) {
                                const uint8_t byte = source[m][(size_t) r * n_in / 2 + h * 8 + i / 2];
                                const int code = i & 1 ? byte >> 4 : byte & 15;
                                isum += (long) kE2m1x2[code] * xq[(size_t) c * n_in + h * 16 + i];
                            }
                            const double scale = scale_half(source[m][qbytes + (size_t) r * n_in / 16 + h]);
                            ref += scale * multipliers[m] * xd[(size_t) c * nb + h / 2] * (double) isum;
                        }
                        const double got = y[(size_t) c * n_out + r];
                        worst = std::max(worst, std::fabs(got - ref));
                        big = std::max(big, std::fabs(ref));
                    }
            }
            const bool ok = worst <= 2e-5 * std::max(big, 1e-9);
            ++total;
            if (!ok) ++bad;
            std::printf("n_in %5d mats %d rows %5d cols %d: max |kernel-cpu| %.3g of %.3g (%.2g) %s\n",
                        n_in, nm, cs.n_out[0], ncols, worst, big, worst / std::max(big, 1e-9), ok ? "ok" : "MISMATCH");
        }
        for (int m = 0; m < nm; ++m) { cudaFree(dev_w[m]); cudaFree(dev_y[m]); }
        cudaFree(dx); cudaFree(dxq); cudaFree(dxd);
    }
    std::printf("%s: %d of %d cases match the CPU reference\n", bad == 0 ? "PASS" : "FAIL", total - bad, total);
    return bad == 0 ? 0 : 1;
}
