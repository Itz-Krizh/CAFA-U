#pragma once
#include <algorithm>
#include <chrono>
#include <exception>
#include <vector>
#include <omp.h>
namespace c4 {
inline unsigned curves_per_stage=16,stages=3;
inline bool extended_sieve=false, deep_search=false, curves_override=false, stage2_reuse=false;
inline uint64_t campaigns=0,curves_started=0,curves_completed=0,curves_cancelled=0,curves_skipped=0,curve_ops=0,stage2_pairs=0,stage2_success=0,ecm_ns=0;
inline void reset(){campaigns=curves_started=curves_completed=curves_cancelled=curves_skipped=curve_ops=stage2_pairs=stage2_success=ecm_ns=0;}
struct Stage{unsigned b1,b2;};
inline constexpr Stage schedule[]={{10000,100000},{50000,500000},{250000,2500000}};
// Opt-in exploratory budgets, NOT calibrated success probabilities.
inline constexpr unsigned deep_counts[]={64,128,256};
inline unsigned count_for(unsigned tier){return deep_search&&!curves_override?deep_counts[tier]:curves_per_stage;}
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
 ECPoint p{u3,v3};
 // Check intermediate batches to salvage cases where both factors
 // divide the final Z coordinate. Replay only the failed batch.
 for(size_t j=0;j<powers.size();){
  if(stop.load(std::memory_order_relaxed)){cancelled=true;return 0;}
  ECPoint before=p;size_t end=std::min(j+64,powers.size());
  for(size_t k=j;k<end;++k)p=emul(p,powers[k],a24,n);
  g=gcdz(p.z,n);
  if(proper(g,n))return g;
  if(g==n){
   for(size_t k=j;k<end;++k){before=emul(before,powers[k],a24,n);g=gcdz(before.z,n);if(proper(g,n))return g;if(g==n)break;}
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
