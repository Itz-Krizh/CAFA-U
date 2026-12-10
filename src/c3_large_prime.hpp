#pragma once
#include <algorithm>
#include <array>
#include <cstdint>
#include <unordered_map>
#include <utility>
#include <vector>
namespace c3 {
inline bool triple_large_prime=false;
inline unsigned triple_span=2,lp_width_cap=48;
inline uint64_t triple_seen=0,lp_stored=0,lp_dependencies=0,lp_dropped=0,lp_reductions=0;
inline void reset_lp(){triple_seen=lp_stored=lp_dependencies=lp_dropped=lp_reductions=0;}
enum class LPStatus { stored, dependency, dropped };
// A parity basis restricted to large-prime rows. Payloads retain the exact
// multiplicative relation represented by each row. Eliminating a common
// prime adds its square root to the payload, not just its parity.
template<class Payload> class LPBasis {
 struct Row {std::vector<uint64_t> primes;Payload payload;};
 std::unordered_map<uint64_t,Row> pivots;
 unsigned width_cap,entry_cap,step_cap;
 public:
 explicit LPBasis(unsigned width=48,unsigned entries=200000,unsigned steps=128):
  width_cap(width),entry_cap(entries),step_cap(steps){}
 size_t size()const{return pivots.size();}
 template<class Cancel,class Combine>
 LPStatus reduce(std::vector<uint64_t> primes,Payload& payload,Cancel cancel,Combine combine){
  primes.erase(std::remove(primes.begin(),primes.end(),uint64_t(1)),primes.end());
  std::sort(primes.begin(),primes.end());
  std::vector<uint64_t> row;
  for(size_t i=0;i<primes.size();){
   size_t j=i+1;while(j<primes.size()&&primes[j]==primes[i])++j;
   for(size_t k=0;k<(j-i)/2;++k)cancel(payload,primes[i]);
   if((j-i)&1)row.push_back(primes[i]);i=j;
  }
  unsigned steps=0;
  while(!row.empty()){
   if(row.size()>width_cap||steps++>=step_cap)return LPStatus::dropped;
   auto it=pivots.find(row.back());
   if(it==pivots.end()){
    if(pivots.size()>=entry_cap)return LPStatus::dropped;
    auto key=row.back();pivots.emplace(key,Row{std::move(row),std::move(payload)});return LPStatus::stored;
   }
   const auto& other=it->second;
   std::vector<uint64_t> next,common;
   size_t a=0,b=0;
   while(a<row.size()||b<other.primes.size()){
    if(b==other.primes.size()||(a<row.size()&&row[a]<other.primes[b]))next.push_back(row[a++]);
    else if(a==row.size()||other.primes[b]<row[a])next.push_back(other.primes[b++]);
    else {common.push_back(row[a]);++a;++b;}
   }
   if(next.size()>width_cap||!combine(payload,other.payload))return LPStatus::dropped;
   for(auto p:common)cancel(payload,p);
   row=std::move(next);
  }
  return LPStatus::dependency;
 }
};
// Split a cofactor into exactly three admissible primes. The caller has
// already divided every factor <= bound. No incomplete split is accepted.
template<class Split,class Prime>
std::array<uint64_t,3> triple_split(uint64_t z,uint64_t bound,uint64_t upper,Split split,Prime prime){
 auto valid=[&](uint64_t p){return p>bound&&p<=upper&&prime(p);};
 uint64_t d=split(z);
 if(d<=1||d>=z||z%d)return {};
 uint64_t q=z/d;
 if(!valid(d)){
  if(!valid(q))return {};
  std::swap(d,q);
 }
 uint64_t e=split(q);
 if(e<=1||e>=q||q%e)return {};
 uint64_t f=q/e;
 if(!valid(e)||!valid(f))return {};
 std::array<uint64_t,3> out{d,e,f};std::sort(out.begin(),out.end());
 return out;
}
}
