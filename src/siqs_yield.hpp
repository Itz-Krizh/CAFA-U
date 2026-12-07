#pragma once
#include <algorithm>
#include <cstdint>
// Deterministic, deliberately cautious heuristic. Full relations arrive in bursts
// as the large-prime graph develops; a low initial yield alone is not failure.
struct SIQSYieldMonitor {
 uint64_t cap=0, target=0, last_positions=0, last_relations=0, projected=0;
 unsigned factor_base_size=0, samples=0, strikes=0;
 bool stopped=false, allow_early_stop=true, pilot_only=false;
 void begin(unsigned f,uint64_t maxpos){factor_base_size=f;target=uint64_t(f)+64;cap=maxpos;}
 bool observe(uint64_t positions,uint64_t relations){
  if(positions<1000000000ULL || positions-last_positions<500000000ULL || positions>=cap)return false;
  const uint64_t dp=positions-last_positions,dr=relations-last_relations;
  const long double lifetime=static_cast<long double>(relations)/positions;
  const long double recent=static_cast<long double>(dr)/dp;
  const long double rate=std::max(lifetime,recent);
  last_positions=positions;last_relations=relations;++samples;
  if(relations>=target){strikes=0;projected=positions;return false;}
  const long double estimate=rate>0?positions+(target-relations)/rate:1.0e18L;
  projected=uint64_t(std::min(estimate,1.0e18L));
  if(samples>=2 && estimate>1.10L*cap)++strikes;else strikes=0;
  stopped=allow_early_stop&&strikes>=2;return stopped;
 }
};
