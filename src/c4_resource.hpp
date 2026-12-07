#pragma once
#include <algorithm>
#include <cstdint>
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
}
