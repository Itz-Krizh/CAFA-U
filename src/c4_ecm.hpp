#pragma once
#include <algorithm>
#include <chrono>
#include <exception>
#include <vector>
#include <omp.h>
#include "c4_resource.hpp"
namespace c4 {
inline unsigned curves_per_stage=16,stages=3;
inline bool balanced_sieve=false, smart_resources=false, adaptive_resources=false;
inline uint64_t resource_ecm_ms=2000,resource_ecm_us=0,resource_waves=0,resource_deferred=0;
inline uint64_t ecm_time_left(){const uint64_t cap=resource_ecm_ms*1000;return resource_ecm_us>=cap?0:cap-resource_ecm_us;}
inline unsigned total_curve_budget=64;
// Shared per-input resource ledger; existing Stats and QSStats counters
// are the source of truth, including recursive residuals.
inline uint64_t remaining_work(uint64_t limit,uint64_t used){return used>=limit?0:limit-used;}
inline unsigned allowed_curves(unsigned requested,const Stats& s){return smart_resources?unsigned(std::min<uint64_t>(requested,remaining_work(total_curve_budget,s.curves))):requested;}
inline unsigned balanced_probe=4,poly_prime_target=8000;
inline bool tune_base=false;
inline uint64_t tune_pilot_positions=500000000, tune_spent_positions=0;
inline unsigned tune_selected_bound=0,tune_trials=0;
inline bool extended_sieve=false, deep_search=false, curves_override=false, stage2_reuse=false,stage1_reuse=false;
inline uint64_t campaigns=0,curves_started=0,curves_completed=0,curves_cancelled=0,curves_skipped=0,curve_ops=0,stage2_pairs=0,stage2_success=0,ecm_ns=0;
inline void reset(){tune_spent_positions=0;tune_selected_bound=tune_trials=0;resource_ecm_us=resource_waves=resource_deferred=0;campaigns=curves_started=curves_completed=curves_cancelled=curves_skipped=curve_ops=stage2_pairs=stage2_success=ecm_ns=0;}
struct Stage{unsigned b1,b2;};
inline constexpr Stage schedule[]={{10000,100000},{50000,500000},{250000,2500000}};
// Opt-in exploratory budgets, NOT calibrated success probabilities.
inline constexpr unsigned deep_counts[]={64,128,256};
inline unsigned count_for(unsigned tier){return deep_search&&!curves_override?deep_counts[tier]:curves_per_stage;}
// Per-curve workspace: exact same Montgomery formulas, no temporary
// point allocations in the prime-power ladder. Never shared by workers.
struct LadderWorkspace {
 ECPoint r,s,t;
 Z u,v,w,h;
 static void mod(Z& a,const Z& n){mpz_mod(a.get_mpz_t(),a.get_mpz_t(),n.get_mpz_t());}
 static void mul(Z& out,const Z& a,const Z& b){mpz_mul(out.get_mpz_t(),a.get_mpz_t(),b.get_mpz_t());}
 static void add(Z& out,const Z& a,const Z& b){mpz_add(out.get_mpz_t(),a.get_mpz_t(),b.get_mpz_t());}
 static void sub(Z& out,const Z& a,const Z& b){mpz_sub(out.get_mpz_t(),a.get_mpz_t(),b.get_mpz_t());}
 static void swap_points(ECPoint& a,ECPoint& b){
  mpz_swap(a.x.get_mpz_t(),b.x.get_mpz_t());mpz_swap(a.z.get_mpz_t(),b.z.get_mpz_t());
 }
 // Safe when out aliases p: all input coordinates are consumed first.
 void dbl(ECPoint& out,const ECPoint& p,const Z& a24,const Z& n){
  ++ec_ops;
  add(u,p.x,p.z);mod(u,n);sub(v,p.x,p.z);mod(v,n);
  mul(u,u,u);mod(u,n);mul(v,v,v);mod(v,n);
  sub(w,u,v);mod(w,n);
  mul(out.x,u,v);mod(out.x,n);
  mul(h,a24,w);add(h,h,v);mul(out.z,w,h);mod(out.z,n);
 }
 // out must not alias p,q,d. Scratch registers are private.
 void diff_add(ECPoint& out,const ECPoint& p,const ECPoint& q,const ECPoint& d,const Z& n){
  ++ec_ops;
  add(u,p.x,p.z);sub(w,q.x,q.z);mul(u,u,w);mod(u,n);
  sub(v,p.x,p.z);add(w,q.x,q.z);mul(v,v,w);mod(v,n);
  add(w,u,v);sub(h,u,v);
  mul(w,w,w);mul(out.x,d.z,w);mod(out.x,n);
  mul(h,h,h);mul(out.z,d.x,h);mod(out.z,n);
 }
 void scalar(ECPoint& p,unsigned long k,const Z& a24,const Z& n){
  if(k==1)return;
  r=p;dbl(s,p,a24,n);
  for(int b=int(std::bit_width(k))-2;b>=0;--b){
   diff_add(t,r,s,p,n);
   if((k>>b)&1){dbl(s,s,a24,n);swap_points(r,t);}
   else{dbl(r,r,a24,n);swap_points(s,t);}
  }
  swap_points(p,r);
 }
};
// Each curve has its own exact arithmetic and counters; the prime powers
// and continuation table are immutable and shared by all workers.
inline Z one_curve(const Z& n,const Z& sigma,const std::vector<unsigned long>& powers,const Continuation& table,Stats& s,const std::atomic<bool>& stop,bool& cancelled){
 ++s.curves;
 Z u=emod(sigma*sigma-5,n),v=emod(4*sigma,n),u3=emod(u*u*u,n),v3=emod(v*v*v,n);
 Z den=emod(16*u3*v,n),g=gcdz(den,n),inv;
 if(proper(g,n))return g;
 if(g!=1||!mpz_invert(inv.get_mpz_t(),den.get_mpz_t(),n.get_mpz_t()))return 0;
 Z w=v-u,a24=emod(w*w*w*(3*u+v)*inv,n);
 Z disc=gcdz(a24*(a24-1),n);
 if(proper(disc,n))return disc;
 if(disc!=1)return 0;
 ECPoint p{u3,v3};LadderWorkspace workspace;
 auto scalar=[&](ECPoint& point,unsigned long k){if(stage1_reuse)workspace.scalar(point,k,a24,n);else point=emul(point,k,a24,n);};
 // Check intermediate batches to salvage cases where both factors
 // divide the final Z coordinate. Replay only the failed batch.
 for(size_t j=0;j<powers.size();){
  if(stop.load(std::memory_order_relaxed)){cancelled=true;return 0;}
  ECPoint before=p;size_t end=std::min(j+64,powers.size());
  for(size_t k=j;k<end;++k)scalar(p,powers[k]);
  g=gcdz(p.z,n);
  if(proper(g,n))return g;
  if(g==n){
   for(size_t k=j;k<end;++k){scalar(before,powers[k]);g=gcdz(before.z,n);if(proper(g,n))return g;if(g==n)break;}
   return 0;
  }
  j=end;
 }
 if(stop.load(std::memory_order_relaxed)){cancelled=true;return 0;}
 g=ecm_stage2(p,a24,n,table,0,s,&stop,&cancelled,stage2_reuse);
 if(proper(g,n))++s.stage2_hits;
 return proper(g,n)?g:Z(0);
}
inline Z campaign(const Z& n,Stage stage,unsigned count,unsigned offset,unsigned threads,Stats& s){
 if(!count)return 0;
 auto start=std::chrono::steady_clock::now();++campaigns;
 auto powers=ecm_powers(stage.b1);Continuation table(stage.b1,stage.b2);
 gmp_randclass rng(gmp_randinit_mt);rng.seed(n+20261204);
 for(unsigned i=0;i<offset;++i)rng.get_z_range(n-6);
 // Pre-generate the deterministic curve sequence. A successful worker
 // stops further work; the winning divisor may depend on thread timing.
 std::vector<Z> sigmas(count),hits(count);
 std::vector<Stats> stats(count);
 std::vector<uint64_t> ops(count);
 std::vector<unsigned char> on_master(count),cancelled(count);
 std::vector<std::exception_ptr> errors(count);
 for(auto& sigma:sigmas)sigma=rng.get_z_range(n-6)+6;
 std::atomic<bool> stop{false};
 #pragma omp parallel for schedule(dynamic,1) num_threads(threads) if(threads>1)
 for(int i=0;i<int(count);++i){
  if(stop.load(std::memory_order_relaxed))continue;
  try{
   on_master[i]=omp_get_thread_num()==0;
   const uint64_t before=ec_ops;
   bool interrupted=false;
   hits[i]=one_curve(n,sigmas[i],powers,table,stats[i],stop,interrupted);
   cancelled[i]=interrupted;
   ops[i]=ec_ops-before;
   if(proper(hits[i],n)&&n%hits[i]==0)stop.store(true,std::memory_order_relaxed);
  }catch(...){errors[i]=std::current_exception();stop.store(true,std::memory_order_relaxed);}
 }
 Z best=0;uint64_t other_ops=0;
 for(unsigned i=0;i<count;++i){
  if(errors[i])std::rethrow_exception(errors[i]);
  s.curves+=stats[i].curves;s.ecm_pairs+=stats[i].ecm_pairs;s.stage2_hits+=stats[i].stage2_hits;
  curves_started+=stats[i].curves;
  curves_cancelled+=cancelled[i];
  curves_completed+=stats[i].curves-cancelled[i];
  curves_skipped+=1-stats[i].curves;
  curve_ops+=ops[i];stage2_pairs+=stats[i].ecm_pairs;stage2_success+=stats[i].stage2_hits;
  if(!on_master[i])other_ops+=ops[i];
  if(!proper(best,n)&&proper(hits[i],n)&&n%hits[i]==0)best=hits[i];
 }
 ec_ops+=other_ops;
 ecm_ns+=std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now()-start).count();
 return best;
}
}
