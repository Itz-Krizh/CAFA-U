#pragma once
#include <algorithm>
#include <cstdint>
#include <cmath>
#include <limits>
namespace c4 {
// Conservative wave scheduler. A pilot estimates wall time per worker
// wave. Predictions guide subsequent launches, never imply a hard deadline.
struct WavePolicy {
 uint64_t wave_us=0;
 unsigned next(unsigned pending,unsigned workers,uint64_t left_us)const{
  if(!pending||!workers||!left_us)return 0;
  if(!wave_us)return std::min(pending,workers);
  uint64_t waves=left_us/wave_us;
  return unsigned(std::min<uint64_t>(pending,std::min<uint64_t>(waves,4)*workers));
 }
 void observe(unsigned count,unsigned workers,uint64_t elapsed_us){
  if(!count||!workers)return;
  const unsigned waves=(count+workers-1)/workers;
  const uint64_t measured=std::max<uint64_t>(1,(elapsed_us+waves-1)/waves);
  // Avoid optimistic drops in the cost estimate within a residual/tier.
  wave_us=std::max(wave_us,measured);
 }
};
 // Estimated total time to restart collection from scratch and solve
 // the matrix. Full-relation yield is a noisy early proxy, not a
 // probability of completion. The quadratic matrix prior is calibrated
 // only to a reference run and must not be treated as a guarantee.
 struct BaseSample {
  unsigned bound=0,rows=0;
  uint64_t positions=0,relations=0,elapsed_us=0;
  double estimate_us()const{
   if(!rows||!positions||relations<100||!elapsed_us)return std::numeric_limits<double>::infinity();
   const double collection=double(elapsed_us)*(double(rows)+64)/double(relations);
   const double scale=double(rows)/57163.;
   return collection+7600000.*scale*scale;
  }
 };
 inline unsigned choose_base(const BaseSample& baseline,const BaseSample* trials,unsigned count){
  double best=baseline.estimate_us();unsigned result=baseline.bound;
  if(!std::isfinite(best))return result; // avoid selecting from uninformative pilots
  for(unsigned i=0;i<count;++i){
   const auto& t=trials[i];double score=t.estimate_us();
   // Require 15% predicted improvement over baseline before switching.
   if(score<baseline.estimate_us()*.85&&score<best){best=score;result=t.bound;}
  }
  return result;
 }
 inline uint64_t pilot_budget(uint64_t remaining,uint64_t cap){
  return std::min(cap,remaining/30); // three trials at most 10% of available positions
 }
}
