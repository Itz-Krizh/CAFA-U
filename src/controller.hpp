#pragma once
// Experimental deterministic policy. Decisions use only observable residual
// size, caller budgets and search outcomes, never expected factors.
struct ControllerEvent {
 const char* engine;
 unsigned bits, factor_base;
 uint64_t budget, positions, elapsed_us;
 bool hit;
};
static bool controller_auto=false, controller_explicit_bound=false, controller_explicit_positions=false;
static std::vector<ControllerEvent> controller_events;
static Z controller_split(const Z& v,uint64_t budget,bool chunks,Stats& s){
 const unsigned bits=width(v);
 auto attempt=[&](const char* engine,uint64_t work,unsigned base,auto fn)->Z{
  const uint64_t before=qs_stats.positions;
  const auto start=std::chrono::steady_clock::now();
  Z d=fn();const bool hit=proper(d,v)&&v%d==0;
  controller_events.push_back({engine,bits,base,work,qs_stats.positions-before,
   uint64_t(std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-start).count()),hit});
  return hit?d:Z(0);
 };
 // Rho budget is cumulative per input; avoid restarting the same trajectory.
 if(s.steps<budget){
  const uint64_t work=bits>=88&&bits<=160?std::min<uint64_t>(budget-s.steps,32768):budget-s.steps;
  Z d=attempt("rho",work,0,[&]{return rho_big(v,s.steps+work,chunks,s);});if(proper(d,v))return d;
 }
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
 if(!controller_explicit_positions&&bits<=160)remaining=std::min<uint64_t>(remaining,469762048);
 unsigned first=bits<=100?3000:bits<=116?6000:bits<=132?10000:bits<=148?25000:bits<=160?22000:bits<=196?80000:1000000;
 uint64_t cap=bits<=100?4194304:bits<=116?8388608:bits<=132?16777216:bits<=148?33554432:bits<=160?100663296:bits<=196?805306368:remaining;
 unsigned fallback=controller_explicit_bound?qs_bound:std::min(qs_bound,bits<=196?250000u:1000000u);
 first=controller_explicit_bound?qs_bound:std::min(first,fallback);
 auto sieve=[&](unsigned base,uint64_t work)->Z{
  if(!work||bits>256||!base)return 0;
  const uint64_t before=qs_stats.positions;
  Z d=attempt("siqs",work,base,[&]{return sieve_dispatch(v,work,base,qs_stats,true);});
  remaining-=std::min(remaining,qs_stats.positions-before);return d;
 };
 if(remaining&&bits<=256){if(Z d=sieve(first,first==fallback?remaining:std::min(remaining,cap));proper(d,v))return d;}
 // Continue with other curves rather than repeating the same first curves.
 if(Z d=ecm(16-early_curves,early_curves);proper(d,v))return d;
 if(remaining&&bits<=256&&first!=fallback){if(Z d=sieve(fallback,remaining);proper(d,v))return d;}
 return 0;
}
