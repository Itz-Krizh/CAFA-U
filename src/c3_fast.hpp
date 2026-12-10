#pragma once
#include <algorithm>
#include <cstdint>
#include <vector>
#include <immintrin.h>
namespace c3 {
inline bool pipeline=true,fast_roots=true,early_lanczos=true,structured=true;
inline int score_bias_quarters=0;
inline unsigned lanczos_threads=0,lp_multiplier=32,single_lp_multiplier=64;
inline uint64_t queued_jobs=0,discarded_jobs=0,filtered_rows=0,filtered_cols=0,filtered_nonzeros=0;
inline void reset_fast(){queued_jobs=discarded_jobs=filtered_rows=filtered_cols=filtered_nonzeros=0;}
inline void update_roots_scalar(unsigned* a,unsigned* b,const unsigned* delta,const unsigned* primes,unsigned n,bool minus){
 for(unsigned i=0;i<n;++i){unsigned p=primes[i],d=minus?delta[i]:p-delta[i];unsigned x=a[i]+d,y=b[i]+d;a[i]=x>=p?x-p:x;b[i]=y>=p?y-p:y;}
}
__attribute__((target("avx2"))) inline void update_roots_avx2(unsigned* a,unsigned* b,const unsigned* delta,const unsigned* primes,unsigned n,bool minus){
 unsigned i=0;
 for(;i+8<=n;i+=8){
  auto p=_mm256_loadu_si256(reinterpret_cast<const __m256i*>(primes+i));
  auto d=_mm256_loadu_si256(reinterpret_cast<const __m256i*>(delta+i));
  if(!minus)d=_mm256_sub_epi32(p,d);
  auto x=_mm256_add_epi32(_mm256_loadu_si256(reinterpret_cast<const __m256i*>(a+i)),d);
  auto y=_mm256_add_epi32(_mm256_loadu_si256(reinterpret_cast<const __m256i*>(b+i)),d);
  x=_mm256_min_epu32(x,_mm256_sub_epi32(x,p));y=_mm256_min_epu32(y,_mm256_sub_epi32(y,p));
  _mm256_storeu_si256(reinterpret_cast<__m256i*>(a+i),x);_mm256_storeu_si256(reinterpret_cast<__m256i*>(b+i),y);
 }
 update_roots_scalar(a+i,b+i,delta+i,primes+i,n-i,minus);
}
inline void update_roots(unsigned* a,unsigned* b,const unsigned* d,const unsigned* p,unsigned n,bool minus){
 if(__builtin_cpu_supports("avx2"))update_roots_avx2(a,b,d,p,n,minus);
 else update_roots_scalar(a,b,d,p,n,minus);
}
}
