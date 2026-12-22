#include <immintrin.h>
#include <cstdint>
#include <algorithm>

static inline __m512 c(float x){return _mm512_set1_ps(x);}
static inline __m512i i(int x){return _mm512_set1_epi32(x);}
static inline __m512 fp8(__m512 v){
    // E4M3FN normal mantissa rounding, preserve signed zeros. At magnitudes
    // below 2^-6 one quantum is 2^-9. Adding 2^14 then subtracting rounds
    // to the nearest multiple of 2^-9 (ties to even).
    const auto sign=_mm512_and_si512(_mm512_castps_si512(v),i(0x80000000));
    const auto m=_mm512_abs_ps(v);
    const auto a=_mm512_min_ps(m,c(448.0f));
    const auto b=_mm512_castps_si512(a);
    const auto r=_mm512_add_epi32(b,_mm512_add_epi32(i(0x7ffff),_mm512_and_si512(_mm512_srli_epi32(b,20),i(1))));
    const auto norm=_mm512_and_si512(r,i(~0xfffff));
    const auto sub=_mm512_sub_ps(_mm512_add_ps(a,c(16384.0f)),c(16384.0f));
    auto z=_mm512_mask_mov_epi32(norm,_mm512_cmp_ps_mask(a,c(0.015625f),_CMP_LT_OQ),_mm512_castps_si512(sub));
    z=_mm512_mask_mov_epi32(z,_mm512_cmp_ps_mask(m,m,_CMP_UNORD_Q),i(0x7ff00000));
    return _mm512_castsi512_ps(_mm512_or_si512(sign,z));
}

template<int mode>
void work(float *p,float *out,int64_t n,int threads){
    const int64_t packets=(n+15)/16;
    #pragma omp parallel for schedule(static) num_threads(threads) if(threads>1 && n>=131072)
    for(int64_t j=0;j<packets;++j){
        const int64_t k=j*16;
        __mmask16 valid=(1u<<std::min<int64_t>(16,n-k))-1;
        auto v=_mm512_maskz_loadu_ps(valid,p+k);
        __m512 y;
        if constexpr(mode==2){
            auto q=_mm512_add_ps(_mm512_mul_ps(v,c(46)),c(308));
            auto r=_mm512_roundscale_ps(q,_MM_FROUND_TO_NEAREST_INT|_MM_FROUND_NO_EXC);
            auto b=_mm512_min_ps(c(583),_mm512_max_ps(c(32),r));
            _mm512_mask_storeu_ps(p+k,valid,b);
            auto h=_mm512_cvtepi32_epi16(_mm512_slli_epi32(_mm512_cvttps_epi32(b),5));
            y=_mm512_cvtph_ps(h);
        } else {
            if constexpr(mode==1) v=_mm512_cvtph_ps(_mm512_cvtps_ph(v,_MM_FROUND_TO_NEAREST_INT|_MM_FROUND_NO_EXC));
            if constexpr(mode==3){
                auto t=_mm512_min_ps(c(4),_mm512_max_ps(c(-4),v));
                auto h=_mm512_sub_ps(c(.447265625f),_mm512_mul_ps(c(.055908203125f),_mm512_abs_ps(t)));
                v=_mm512_mul_ps(v,_mm512_add_ps(c(.89453125f),_mm512_mul_ps(t,h)));
            }
            y=fp8(v);
        }
        _mm512_mask_storeu_ps(out+k,valid,y);
    }
}
extern "C" void apply(float *p,float *out,int64_t n,int mode,int threads){
    switch(mode){
    case 0:work<0>(p,out,n,threads);break;
    case 1:work<1>(p,out,n,threads);break;
    case 2:work<2>(p,out,n,threads);break;
    case 3:work<3>(p,out,n,threads);break;
    }
}
