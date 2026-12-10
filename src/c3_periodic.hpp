#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <numeric>
#include <stdexcept>
#include <vector>
namespace c3 {
inline bool periodic_wheel=true, native_lift=true, quick_log=true, bounded_add=true;
inline unsigned wheel_prime=7;
// The product of distinct primes <=11 is at most 2310. All root
// progressions repeat after that period. No prime-power contributions
// are included here; those are added by the regular lift stage.
inline unsigned wheel_fill(uint16_t* dst,unsigned len,const std::vector<unsigned>& primes,const std::vector<unsigned>& starts1,const std::vector<unsigned>& starts2,const std::vector<uint16_t>& weights,unsigned cutoff){
 unsigned count=0,period=1;
 while(count<primes.size()&&primes[count]<=cutoff){period*=primes[count];++count;}
 if(!count)return 0;
 std::array<uint16_t,2310> pattern{};
 if(period>pattern.size())throw std::logic_error("wheel period overflow");
 for(unsigned j=0;j<count;++j){
  unsigned p=primes[j];for(unsigned i=starts1[j];i<period;i+=p)pattern[i]+=weights[j];
  if(starts1[j]!=starts2[j])for(unsigned i=starts2[j];i<period;i+=p)pattern[i]+=weights[j];
 }
 unsigned copied=std::min(period,len);std::memcpy(dst,pattern.data(),copied*sizeof(uint16_t));
 while(copied<len){unsigned n=std::min(copied,len-copied);std::memcpy(dst+copied,dst,n*sizeof(uint16_t));copied+=n;}
 return count;
}
// a,b,c are residues modulo a multiple of m. m <= 2^22
// in the collector, hence both Horner products fit in uint64_t.
inline uint64_t eval_mod(uint64_t a,uint64_t b,uint64_t c,uint64_t r,uint64_t m){
 return (((a*r+2*b)%m)*r+c)%m;
}
inline uint64_t lift_step(uint64_t a,uint64_t b,uint64_t c,uint64_t r,uint64_t mod,unsigned p,unsigned derivative_inverse){
 uint64_t m=mod*p,q=eval_mod(a,b,c,r,m);
 if(q%mod)throw std::logic_error("native lift root mismatch");
 unsigned delta=uint64_t((p-q/mod)%p)*derivative_inverse%p;
 return r+mod*delta;
}
// For nonzero integer q with |q| < 2^bits, the number of
// distinct/logged prime occurrences is <= bits, and each rounded-up
// log weight adds at most 1 unit (plus a conservative FP allowance).
inline bool safe_score_bound(unsigned bits,float scale){
 return double(bits)*(double(scale)*0.693148+1.01)+2<65535.;
}
}
