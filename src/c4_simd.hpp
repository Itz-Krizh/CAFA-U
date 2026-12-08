#pragma once
#include <algorithm>
#include <cstdint>
#include <immintrin.h>
#include <stdexcept>
#include <string_view>
namespace c4 {
enum class SieveKernel {scalar,automatic,avx2,avx512};
inline SieveKernel sieve_kernel=SieveKernel::scalar;
inline unsigned simd_prime=19;
inline bool have_avx2(){return __builtin_cpu_supports("avx2");}
inline bool have_avx512(){return __builtin_cpu_supports("avx512f")&&__builtin_cpu_supports("avx512bw");}
inline SieveKernel active_kernel(){
 if(sieve_kernel==SieveKernel::automatic)return have_avx512()?SieveKernel::avx512:have_avx2()?SieveKernel::avx2:SieveKernel::scalar;
 if(sieve_kernel==SieveKernel::avx512&&!have_avx512())return SieveKernel::scalar;
 if(sieve_kernel==SieveKernel::avx2&&!have_avx2())return SieveKernel::scalar;
 return sieve_kernel;
}
inline const char* kernel_name(SieveKernel k){
 switch(k){case SieveKernel::automatic:return "auto";case SieveKernel::avx2:return "avx2";case SieveKernel::avx512:return "avx512";default:return "scalar";}
}
inline SieveKernel parse_kernel(std::string_view k){
 if(k=="scalar")return SieveKernel::scalar;
 if(k=="auto")return SieveKernel::automatic;
 if(k=="avx2")return SieveKernel::avx2;
 if(k=="avx512")return SieveKernel::avx512;
 throw std::invalid_argument("c4-simd requires scalar, auto, avx2 or avx512");
}
// Exact base-prime marking, including equal roots. A pattern of p
// vectors repeats because p*lanes is a multiple of p. Generate it
// once per polynomial and prime; the hot loop has no modular division,
// scatter, or overlapping vector writes. Prime powers are separate.
template<bool Plain> inline void scalar_mark(uint16_t* dst,unsigned len,unsigned p,unsigned a,unsigned b,uint16_t w){
 auto add=[&](unsigned i){unsigned v=unsigned(dst[i])+w;dst[i]=Plain?uint16_t(v):uint16_t(std::min(v,65535u));};
 for(unsigned i=a;i<len;i+=p)add(i);
 if(a!=b)for(unsigned i=b;i<len;i+=p)add(i);
}
template<unsigned L> inline void mark_pattern(uint16_t* pattern,unsigned p,unsigned a,unsigned b,uint16_t w){
 std::fill_n(pattern,p*L,uint16_t(0));
 for(unsigned i=a;i<p*L;i+=p)pattern[i]=w;
 if(a!=b)for(unsigned i=b;i<p*L;i+=p)pattern[i]=w;
}
template<bool Plain> __attribute__((target("avx2"))) inline void mark_avx2(uint16_t* dst,unsigned len,unsigned p,unsigned a,unsigned b,uint16_t w){
 if(p>31){scalar_mark<Plain>(dst,len,p,a,b,w);return;}
 alignas(32) uint16_t pat[31*16];mark_pattern<16>(pat,p,a,b,w);
 const unsigned period=p*16;unsigned i=0;
 for(;len-i>=period;i+=period){
  for(unsigned j=0;j<period;j+=16){
   auto x=_mm256_loadu_si256(reinterpret_cast<const __m256i*>(dst+i+j));
   auto y=_mm256_load_si256(reinterpret_cast<const __m256i*>(pat+j));
   auto z=Plain?_mm256_add_epi16(x,y):_mm256_adds_epu16(x,y);
   _mm256_storeu_si256(reinterpret_cast<__m256i*>(dst+i+j),z);
  }
 }
 for(unsigned j=0;i<len;++i,++j){unsigned v=unsigned(dst[i])+pat[j];dst[i]=Plain?uint16_t(v):uint16_t(std::min(v,65535u));}
}
template<bool Plain> __attribute__((target("avx512f,avx512bw"))) inline void mark_avx512(uint16_t* dst,unsigned len,unsigned p,unsigned a,unsigned b,uint16_t w){
 if(p>31){scalar_mark<Plain>(dst,len,p,a,b,w);return;}
 alignas(64) uint16_t pat[31*32];mark_pattern<32>(pat,p,a,b,w);
 const unsigned period=p*32;unsigned i=0;
 for(;len-i>=period;i+=period){
  for(unsigned j=0;j<period;j+=32){
   auto x=_mm512_loadu_si512(dst+i+j);
   auto y=_mm512_load_si512(pat+j);
   auto z=Plain?_mm512_add_epi16(x,y):_mm512_adds_epu16(x,y);
   _mm512_storeu_si512(dst+i+j,z);
  }
 }
 for(unsigned j=0;i<len;++i,++j){unsigned v=unsigned(dst[i])+pat[j];dst[i]=Plain?uint16_t(v):uint16_t(std::min(v,65535u));}
}
template<bool Plain> inline void mark(SieveKernel k,uint16_t* dst,unsigned len,unsigned p,unsigned a,unsigned b,uint16_t w){
 if(k==SieveKernel::avx2)mark_avx2<Plain>(dst,len,p,a,b,w);
 else if(k==SieveKernel::avx512)mark_avx512<Plain>(dst,len,p,a,b,w);
 else scalar_mark<Plain>(dst,len,p,a,b,w);
}
}
