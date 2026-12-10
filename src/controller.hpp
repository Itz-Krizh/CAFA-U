#pragma once
// Experimental deterministic policy. Decisions use only observable residual
// size, caller budgets and search outcomes, never expected factors.
struct ControllerEvent {
 const char* engine;
 unsigned bits, factor_base;
 uint64_t budget, positions, elapsed_us;
 bool hit;
 uint64_t relations=0,projected_positions=0;
 unsigned factor_base_size=0,progress_samples=0;
 const char* stop_reason="";
};
static bool controller_explicit_bound=false, controller_explicit_positions=false;
static std::vector<ControllerEvent> controller_events;
static Z controller_split(const Z& v,uint64_t budget,bool chunks,Stats& s){
 const unsigned bits=width(v);
 auto attempt=[&](const char* engine,uint64_t work,unsigned base,auto fn)->Z{
  const uint64_t before=qs_stats.positions, before_relations=qs_stats.relations;
  const auto start=std::chrono::steady_clock::now();
  Z d=fn();const bool hit=proper(d,v)&&v%d==0;
  controller_events.push_back({engine,bits,base,work,qs_stats.positions-before,
   uint64_t(std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-start).count()),hit});
  controller_events.back().relations=qs_stats.relations-before_relations;
  controller_events.back().stop_reason=hit?"factor_found":"no_factor";
  return hit?d:Z(0);
 };
 // Rho budget is cumulative per input; avoid restarting the same trajectory.
 if(s.steps<budget){
  const uint64_t work=bits>=88&&bits<=160?std::min<uint64_t>(budget-s.steps,32768):budget-s.steps;
  Z d=attempt("rho",work,0,[&]{return rho_big(v,s.steps+work,chunks,s);});if(proper(d,v))return d;
 }
 #ifdef CAFA_CORE_IV
 if(bits>256){
  unsigned threads=std::clamp(setting("CAFA_COLLECT_THREADS",4),1u,16u),offset=0;
#ifdef CAFA_HAVE_GMP_ECM
  for(unsigned i=0;i<c4::stages;++i){
   auto stage=c4::gmp_schedule[i];unsigned count=c4::curves_per_stage*(c4::gmp_curves_explicit?1:i+1);
   Z d=attempt("c4_gmp_ecm",count,stage.b1,[&]{return c4::gmp_campaign(v,stage,count,offset,threads,s);});
   offset+=count;
   if(proper(d,v)){++s.ecm;return d;}
  }
#else
  for(unsigned i=0;i<c4::stages;++i){
   auto stage=c4::schedule[i];unsigned count=c4::curves_per_stage;
   Z d=attempt("c4_ecm",count,stage.b1,[&]{return c4::campaign(v,stage,count,offset,threads,s);});
   offset+=count;
   if(proper(d,v)){++s.ecm;return d;}
  }
#endif
#ifdef CAFA_CORE_V
  // Only the prospective Core V build extends the msiqs dispatch band.
  if(c4::use_msiqs && bits<=320) {
   return attempt("core5_msiqs",0,0,[&]{return c4::msiqs_split(v,threads);});
  }
#endif
  // Experimental extension only with explicit work and factor-base
  // budgets; failure remains unresolved, never reported as prime.
  if(c4::extended_sieve&&bits<=288&&controller_explicit_bound&&controller_explicit_positions&&qs_positions){
   return attempt("c4_siqs",qs_positions,qs_bound,[&]{return siqs_resumable(v,qs_positions,qs_bound,qs_stats,true,true);});
  }
  return 0;
 }
#endif
#ifdef CAFA_HAVE_MSIQS
 if(c4::use_msiqs && bits > 224 && bits <= 256) {
  const unsigned threads = setting("CAFA_COLLECT_THREADS", 4);
  Z d = attempt("c4_msiqs", 0, 0, [&]{ return c4::msiqs_split(v, threads); });
  if(proper(d,v)) return d;
 }
#endif
 const unsigned early_curves=bits>160?16:bits>100?2:0;
 auto ecm=[&](unsigned count,unsigned offset)->Z{
  if(!count)return 0;
  Z d=attempt("ecm",count,0,[&]{return ecm_search(v,10000,100000,count,0,s,offset);});
  if(proper(d,v))++s.ecm;return d;
 };
 if(Z d=ecm(early_curves,0);proper(d,v))return d;
 // Preserve the 256-bit dispatch ceiling. Position budget is shared by
 // both sieve stages for this residual, rather than reset for each stage.
 uint64_t remaining=qs_positions;
#ifdef CAFA_RELEASE_CONTROLLER
 // Give the native fallback enough room for a balanced 256-bit search.
 if(bits>224&&bits<=256&&!controller_explicit_bound&&!controller_explicit_positions)
  remaining=48000000000ULL;
#endif
 if(!controller_explicit_positions&&bits<=160)remaining=std::min<uint64_t>(remaining,469762048);
 unsigned first=bits<=100?3000:bits<=116?6000:bits<=132?10000:bits<=148?25000:bits<=160?22000:bits<=196?80000:1000000;
 uint64_t cap=bits<=100?4194304:bits<=116?8388608:bits<=132?16777216:bits<=148?33554432:bits<=160?100663296:bits<=196?805306368:remaining;
 unsigned fallback=controller_explicit_bound?qs_bound:std::min(qs_bound,bits<=196?250000u:1000000u);
 first=controller_explicit_bound?qs_bound:std::min(first,fallback);
 auto sieve=[&](unsigned base,uint64_t work,SIQSYieldMonitor* monitor=nullptr)->Z{
  if(!work||bits>256||!base)return 0;
  const uint64_t before=qs_stats.positions;
  Z d=attempt("siqs",work,base,[&]{return monitor?siqs_resumable(v,work,base,qs_stats,true,true,monitor):sieve_dispatch(v,work,base,qs_stats,true);});
  if(monitor){auto& e=controller_events.back();e.factor_base_size=monitor->factor_base_size;e.progress_samples=monitor->samples;e.projected_positions=monitor->projected;if(monitor->stopped)e.stop_reason="projected_budget_exhaustion";}
  remaining-=std::min(remaining,qs_stats.positions-before);return d;
 };
 // Experimental near-224-bit policy: preserve a full original fallback allowance.
 // Explicit factor bases disable the pilot; explicit position caps are never raised.
 if(bits>=208&&bits<=224&&!controller_explicit_bound){
  constexpr uint64_t reserve=4500000000ULL;
  if(!controller_explicit_positions)remaining=2*reserve;
  if(remaining>=reserve+1500000000ULL){
   SIQSYieldMonitor monitor;
   const uint64_t pilot=std::min(reserve,remaining-reserve);
   // At exact 224 bits, prefer a middle bound to reduce pilot failures.
   unsigned pilot_bound=bits==224?500000:350000;
#ifdef CAFA_CORE_III_MATH
   if(c3::pilot_bound_override)pilot_bound=c3::pilot_bound_override;
#endif
   monitor.allow_early_stop=pilot_bound==350000;
#ifdef CAFA_CORE_III_MATH
   monitor.allow_early_stop=monitor.allow_early_stop||c3::adaptive_pilot;
#endif
   if(Z d=sieve(pilot_bound,pilot,&monitor);proper(d,v))return d;
   if(Z d=sieve(fallback,std::min(remaining,reserve));proper(d,v))return d;
   return 0;
  }
 }
 if(remaining&&bits<=256){if(Z d=sieve(first,first==fallback?remaining:std::min(remaining,cap));proper(d,v))return d;}
 // Continue with other curves rather than repeating the same first curves.
 if(Z d=ecm(16-early_curves,early_curves);proper(d,v))return d;
 if(remaining&&bits<=256&&first!=fallback){if(Z d=sieve(fallback,remaining);proper(d,v))return d;}
 return 0;
}
