#pragma once
#include <cmath>
#include <cstdint>
#include <algorithm>
namespace c3 {
inline unsigned family_trials=8,dlp_effort=256,pilot_bound_override=0;
inline bool two_powers=true,filter_probe=true,fast_cofactor=true,adaptive_pilot=false;
inline uint64_t families=0,family_options=0,filter_probes=0,early_probe_hits=0;
inline double family_score_sum=0;
inline void reset_math(){families=family_options=filter_probes=early_probe_hits=0;family_score_sum=0;}
// Mean log |a*t^2 - 1/a| for t uniform on [0,1], ignoring
// the small horizontal shift B/A/M. Integrable at a*t^2=1/a.
// a=A*M/sqrt(N'). Lower is a smoothness proxy, not a probability.
inline double family_score(double a){
 if(!(a>0)||!std::isfinite(a))return INFINITY;
 double r=1/a;
 auto xlog=[](double x){return x==0?0.:x*std::log(std::abs(x));};
 return std::log(a)+xlog(1+r)+xlog(1-r)-2;
}
}
