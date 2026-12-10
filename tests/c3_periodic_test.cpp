#include "c3_periodic.hpp"
#include <cassert>
#include <random>
int main(){
 std::mt19937 rng(42);
 for(unsigned t=0;t<500;++t){
  std::vector<unsigned> p{2,3,5,7,11},a,b;std::vector<uint16_t>w;
  for(auto q:p){a.push_back(rng()%q);b.push_back(rng()%q);w.push_back(uint16_t(256*std::log(q)+1));}
  unsigned len=1+rng()%10000,cutoff=p[rng()%p.size()];std::vector<uint16_t> got(len),want(len);
  unsigned count=c3::wheel_fill(got.data(),len,p,a,b,w,cutoff);
  for(unsigned j=0;j<count;++j)for(unsigned i=0;i<len;++i)if(i%p[j]==a[j]||i%p[j]==b[j])want[i]+=w[j];
  assert(got==want);
 }
 // Exact native Hensel lifts of (x-root)*(x-other) and signed coefficients.
 for(unsigned p:{3u,5u,7u,17u,251u})for(unsigned t=0;t<1000;++t){
  uint64_t maxmod=p;while(maxmod<=524288u/p)maxmod*=p;
  uint64_t root=rng()%maxmod,other=rng()%maxmod;if(root%p==other%p)continue;
  uint64_t a=1,b=0,c=root*other%maxmod;
  uint64_t inv2=(maxmod+1)/2;b=((maxmod-(root+other)%maxmod)*inv2)%maxmod;
  unsigned deriv=(root+p-other%p)%p;unsigned inv=1;while(deriv*inv%p!=1)++inv;
  uint64_t mod=p,r=root%p;
  while(mod<maxmod){r=c3::lift_step(a,b,c,r,mod,p,inv);mod*=p;assert(r==root%mod);}
 }
 assert(c3::safe_score_bound(160,256));assert(!c3::safe_score_bound(400,256));
}
