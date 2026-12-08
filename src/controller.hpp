#pragma once
#include <string_view>
// Experimental deterministic policy. Decisions use only observable residual
// size, caller budgets and search outcomes, never expected factors.
struct ControllerEvent {
 const char* engine;
 unsigned bits, factor_base;
 uint64_t budget, positions, elapsed_us;
 bool hit;
 uint64_t relations=0,projected_positions=0;
 unsigned factor_base_size=0,progress_samples=0;
 unsigned workers=0,curve_offset=0;
 uint64_t estimated_wave_us=0,estimated_total_us=0;
 const char* stop_reason="";
};
static bool controller_auto=false, controller_explicit_bound=false, controller_explicit_positions=false;
static std::vector<ControllerEvent> controller_events;
static Z controller_split(const Z& v,uint64_t budget,bool chunks,Stats& s){
 const unsigned bits=width(v);
 uint64_t input_sieve_budget=qs_positions;
#ifdef CAFA_CORE_IV
 if(c4::smart_resources)input_sieve_budget=c4::remaining_work(qs_positions,qs_stats.positions);
#endif
 auto attempt=[&](const char* engine,uint64_t work,unsigned base,auto fn)->Z{
  const uint64_t before=qs_stats.positions, before_relations=qs_stats.relations;
  const auto start=std::chrono::steady_clock::now();
  Z d=fn();const bool hit=proper(d,v)&&v%d==0;
  controller_events.push_back({engine,bits,base,work,qs_stats.positions-before,
   uint64_t(std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-start).count()),hit});
  controller_events.back().relations=qs_stats.relations-before_relations;
#ifdef CAFA_CORE_IV
  if(c4::adaptive_resources&&(std::string_view(engine)=="ecm"||std::string_view(engine)=="c4_ecm"))c4::resource_ecm_us+=controller_events.back().elapsed_us;
#endif
  controller_events.back().stop_reason=hit?"factor_found":"no_factor";
  return hit?d:Z(0);
 };
 // Rho budget is cumulative per input; avoid restarting the same trajectory.
 if(s.steps<budget){
  const uint64_t work=bits>=88&&bits<=160?std::min<uint64_t>(budget-s.steps,32768):budget-s.steps;
  Z d=attempt("rho",work,0,[&]{return rho_big(v,s.steps+work,chunks,s);});if(proper(d,v))return d;
 }
 #ifdef CAFA_CORE_IV
 auto high_ecm=[&](c4::Stage stage,unsigned requested,unsigned& offset,unsigned threads)->Z{
  if(!c4::adaptive_resources){
   const unsigned count=c4::allowed_curves(requested,s);
   if(!count)return 0;
   Z d=attempt("c4_ecm",count,stage.b1,[&]{return c4::campaign(v,stage,count,offset,threads,s);});
   offset+=count;return d;
  }
  c4::WavePolicy policy;
  unsigned pending=c4::allowed_curves(requested,s);
  while(pending){
   const unsigned count=policy.next(pending,threads,c4::ecm_time_left());
   if(!count){c4::resource_deferred+=pending;break;}
   const unsigned workers=std::min(threads,count);
   const uint64_t estimate=policy.wave_us;
   Z d=attempt("c4_ecm",count,stage.b1,[&]{return c4::campaign(v,stage,count,offset,workers,s);});
   auto& e=controller_events.back();e.workers=workers;e.estimated_wave_us=estimate;e.curve_offset=offset;
   ++c4::resource_waves;
   offset+=count;pending-=count;
   if(proper(d,v))return d;
   policy.observe(count,workers,e.elapsed_us);
  }
  return 0;
 };
 // Balanced experiment: spend only a short, explicitly bounded ECM
 // probe before SIQS. Never apply this policy to arbitrary larger inputs.
 if(c4::balanced_sieve&&bits>=240&&bits<=320){
  unsigned threads=std::clamp(setting("CAFA_COLLECT_THREADS",4),1u,16u);
  unsigned offset=0;
  if(Z d=high_ecm(c4::schedule[0],c4::balanced_probe,offset,threads);proper(d,v)){++s.ecm;return d;}
  if(input_sieve_budget&&qs_bound){
   unsigned selected=qs_bound;
   uint64_t remaining=input_sieve_budget;
#if defined(CAFA_CORE_III_NEXT) && defined(CAFA_HAVE_BLANCZOS)
   if(c4::tune_base&&c3::use_lanczos){
    const uint64_t pilot=c4::pilot_budget(remaining,c4::tune_pilot_positions);
    if(pilot>=1048576){
     const unsigned candidates[]={qs_bound,std::max(1000u,qs_bound*3/4),std::max(1000u,qs_bound/2)};
     c4::BaseSample samples[3];unsigned count=0;
     for(unsigned bound:candidates){
      if(count&&samples[count-1].bound==bound)continue;
      const uint64_t work=std::min(pilot,remaining);
      if(!work)break;
      SIQSYieldMonitor probe;probe.allow_early_stop=false;probe.pilot_only=true;
      Z d=attempt("c4_base_pilot",work,bound,[&]{return siqs_resumable(v,work,bound,qs_stats,true,true,&probe);});
      auto& e=controller_events.back();e.factor_base_size=probe.factor_base_size;e.progress_samples=probe.samples;
      auto& sample=samples[count++];sample={bound,probe.factor_base_size,e.positions,e.relations,e.elapsed_us};
      const double score=sample.estimate_us();
      if(std::isfinite(score))e.estimated_total_us=uint64_t(std::min(score,1.e18));
      remaining-=std::min(remaining,e.positions);
      c4::tune_spent_positions+=e.positions;++c4::tune_trials;
      e.stop_reason=proper(d,v)?"factor_found":"pilot_complete";
      if(proper(d,v)){c4::tune_selected_bound=bound;return d;}
      // If the reference pilot is uninformative, preserve the rest of
      // the budget rather than paying for two more speculative trials.
      if(count==1&&!std::isfinite(score))break;
     }
     if(count)selected=c4::choose_base(samples[0],samples+1,count-1);
    }
   }
#endif
   if(c4::tune_base)c4::tune_selected_bound=selected;
   if(!remaining)return 0;
   SIQSYieldMonitor monitor;
   monitor.allow_early_stop=false;
   Z d=attempt("c4_balanced_siqs",remaining,selected,[&]{return siqs_resumable(v,remaining,selected,qs_stats,true,true,&monitor);});
   auto& e=controller_events.back();
   e.factor_base_size=monitor.factor_base_size;e.progress_samples=monitor.samples;e.projected_positions=monitor.projected;
   return d;
  }
  return 0;
 }
 if(bits>256){
  unsigned threads=std::clamp(setting("CAFA_COLLECT_THREADS",4),1u,16u),offset=0;
  for(unsigned i=0;i<c4::stages;++i){
   if(!c4::allowed_curves(c4::count_for(i),s))break;
   if(c4::adaptive_resources&&!c4::ecm_time_left())break;
   Z d=high_ecm(c4::schedule[i],c4::count_for(i),offset,threads);
   if(proper(d,v)){++s.ecm;return d;}
  }
  // Experimental extension only with explicit work and factor-base
  // budgets; failure remains unresolved, never reported as prime.
  if(c4::extended_sieve&&bits<=288&&controller_explicit_bound&&controller_explicit_positions&&input_sieve_budget){
   return attempt("c4_siqs",input_sieve_budget,qs_bound,[&]{return siqs_resumable(v,input_sieve_budget,qs_bound,qs_stats,true,true);});
  }
  return 0;
 }
#endif
 const unsigned early_curves=bits>160?16:bits>100?2:0;
 auto ecm=[&](unsigned count,unsigned offset)->Z{
#ifdef CAFA_CORE_IV
  count=c4::allowed_curves(count,s);
  if(c4::adaptive_resources&&!c4::ecm_time_left())count=0;
#endif
  if(!count)return 0;
  Z d=attempt("ecm",count,0,[&]{return ecm_search(v,10000,100000,count,0,s,offset);});
  if(proper(d,v))++s.ecm;return d;
 };
 if(Z d=ecm(early_curves,0);proper(d,v))return d;
 // Preserve the 256-bit dispatch ceiling. Position budget is shared by
 // both sieve stages for this residual, rather than reset for each stage.
 uint64_t remaining=input_sieve_budget;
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
