#pragma once
#include <algorithm>
#include <cstdint>
#include <vector>
namespace c4 {
inline bool cache_sieve=false;
inline unsigned cache_inner=4096,cache_small_prime=1024;
struct DirectMark {
 unsigned p,a,b;
 uint16_t weight;
 bool two;
};
// Root cursors remain absolute across adjacent blocks. Plain additions
// are only enabled by the existing collector's proven score bound.
template<bool Plain> inline void add_score(uint16_t& x,uint16_t w){
 if constexpr(Plain)x=uint16_t(unsigned(x)+w);
 else x=uint16_t(std::min(unsigned(x)+w,65535u));
}
template<bool Plain> inline void advance_root(uint16_t* dst,unsigned hi,unsigned p,unsigned& start,uint16_t w){
 unsigned i=start;
 for(;i+7*p<hi;i+=8*p){
  add_score<Plain>(dst[i],w);add_score<Plain>(dst[i+p],w);
  add_score<Plain>(dst[i+2*p],w);add_score<Plain>(dst[i+3*p],w);
  add_score<Plain>(dst[i+4*p],w);add_score<Plain>(dst[i+5*p],w);
  add_score<Plain>(dst[i+6*p],w);add_score<Plain>(dst[i+7*p],w);
 }
 for(;i<hi;i+=p)add_score<Plain>(dst[i],w);
 start=i;
}
template<bool Plain> inline void mark_range(uint16_t* dst,unsigned hi,std::vector<DirectMark>& marks,unsigned begin,unsigned end){
 for(unsigned j=begin;j<end;++j){
  auto& m=marks[j];advance_root<Plain>(dst,hi,m.p,m.a,m.weight);
  if(m.two)advance_root<Plain>(dst,hi,m.p,m.b,m.weight);
 }
}
template<bool Plain> inline void mark_cache_block(uint16_t* dst,unsigned lo,unsigned hi,unsigned inner,std::vector<DirectMark>& marks,unsigned split){
 // Dense small-prime contributions are completed in L1-sized tiles.
 for(unsigned start=lo;start<hi;start+=inner)
  mark_range<Plain>(dst,std::min(hi,start+inner),marks,0,split);
 // Less frequent direct hits traverse only the enclosing outer block.
 mark_range<Plain>(dst,hi,marks,split,unsigned(marks.size()));
}
// Packed bucket positions use local offsets, not global sieve indexes.
// Retain the old wide-hit representation if the factor-base index does
// not fit in the remaining bits.
struct PackedHits {
 unsigned shift=0,mask=0;
 PackedHits(unsigned block,unsigned factor_base){
  if(!block||(block&(block-1)))return;
  unsigned s=0;while((1u<<s)<block)++s;
  if(uint64_t(factor_base)>(uint64_t(1)<<(32-s)))return;
  shift=s;mask=block-1;
 }
 bool enabled()const{return shift!=0;}
 uint32_t encode(unsigned pos,unsigned index)const{return (uint32_t(index)<<shift)|(pos&mask);}
 unsigned offset(uint32_t hit)const{return hit&mask;}
 unsigned index(uint32_t hit)const{return hit>>shift;}
};
}
