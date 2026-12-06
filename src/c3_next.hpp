#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>
#include <queue>
#include <type_traits>
namespace c3 {
inline bool integer_sieve=true, use_lanczos=true;
inline unsigned batch_multiplier=4, half_interval=65536, bucket=16384;
inline unsigned lanczos_calls=0,lanczos_valid=0,lanczos_fallbacks=0;
inline uint64_t lanczos_ns=0;
inline void reset_next(){lanczos_calls=lanczos_valid=lanczos_fallbacks=0;lanczos_ns=0;}
inline constexpr float scale=128.f;
template<class T> inline T weight(float f){
 if constexpr(std::is_same_v<T,uint16_t>)return uint16_t(std::ceil(double(f)*scale));
 else return f;
}
template<class T> inline void accumulate(T& v,T w){
 if constexpr(std::is_same_v<T,uint16_t>){unsigned a=unsigned(v)+w;v=uint16_t(std::min(a,65535u));}
 else v+=w;
}
template<class T> inline float score(T v){
 if constexpr(std::is_same_v<T,uint16_t>)return float(v)/scale+0.002f;
 else return v;
}
// Remove singleton rows and their incident columns, preserving original
// indices. A singleton's column cannot participate in any dependency.
struct Filtered {
 std::vector<uint32_t> coords, originals;
 unsigned rows=0;
};
inline Filtered filter(unsigned rows,const std::vector<std::vector<unsigned>>& cols){
 std::vector<std::vector<unsigned>> adj(rows);
 std::vector<unsigned> degree(rows);
 std::vector<unsigned char> live(cols.size(),1);
 for(unsigned j=0;j<cols.size();++j)for(auto r:cols[j]){adj[r].push_back(j);++degree[r];}
 std::queue<unsigned> q;
 for(unsigned r=0;r<rows;++r)if(degree[r]==1)q.push(r);
 while(!q.empty()){
  unsigned r=q.front();q.pop();if(degree[r]!=1)continue;
  for(auto j:adj[r])if(live[j]){
   live[j]=0;
   for(auto k:cols[j])if(--degree[k]==1)q.push(k);
   break;
  }
 }
 Filtered out;std::vector<unsigned> remap(rows);
 for(unsigned r=0;r<rows;++r)if(degree[r])remap[r]=out.rows++;
 for(unsigned j=0;j<cols.size();++j)if(live[j]){
  unsigned k=out.originals.size();out.originals.push_back(j);
  for(auto r:cols[j]){out.coords.push_back(remap[r]);out.coords.push_back(k);}
 }
 return out;
}
}
#ifdef CAFA_HAVE_BLANCZOS
extern "C" uint32_t blanczos(const uint32_t*,uint64_t,uint32_t,uint32_t,uint64_t*);
#endif
