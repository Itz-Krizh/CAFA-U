#pragma once
#include <algorithm>
#include <chrono>
#include <exception>
#include <vector>
#include <omp.h>
namespace c4 {
inline unsigned curves_per_stage=16,stages=3;
inline bool extended_sieve=false;
inline uint64_t campaigns=0,curves_completed=0,curve_ops=0,stage2_success=0,ecm_ns=0;
inline void reset(){campaigns=curves_completed=curve_ops=stage2_success=ecm_ns=0;}
struct Stage{unsigned b1,b2;};
inline constexpr Stage schedule[]={{10000,100000},{50000,500000},{250000,2500000}};
// Each curve has its own exact arithmetic and counters; the prime powers
// and continuation table are immutable and shared by all workers.
inline Z one_curve(const Z& n,const Z& sigma,const std::vector<unsigned long>& powers,const Continuation& table,Stats& s){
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
 g=ecm_stage2(p,a24,n,table,0,s);
 if(proper(g,n))++s.stage2_hits;
 return proper(g,n)?g:Z(0);
}
inline Z campaign(const Z& n,Stage stage,unsigned count,unsigned offset,unsigned threads,Stats& s){
 if(!count)return 0;
 auto start=std::chrono::steady_clock::now();++campaigns;
 auto powers=ecm_powers(stage.b1);Continuation table(stage.b1,stage.b2);
 gmp_randclass rng(gmp_randinit_mt);rng.seed(n+20261204);
 for(unsigned i=0;i<offset;++i)rng.get_z_range(n-6);
 // Deterministic batches and smallest successful curve index.
 // No random generator or mutable GMP value is shared between workers.
 for(unsigned begin=0;begin<count;){
  unsigned batch=std::min(threads,count-begin);
  std::vector<Z> sigmas(batch),hits(batch);std::vector<Stats> stats(batch);
  std::vector<uint64_t> ops(batch);std::vector<unsigned char> on_master(batch);std::vector<std::exception_ptr> errors(batch);
  for(auto& sigma:sigmas)sigma=rng.get_z_range(n-6)+6;
  #pragma omp parallel for schedule(static) num_threads(threads) if(threads>1)
  for(int i=0;i<int(batch);++i){
   try{on_master[i]=omp_get_thread_num()==0;uint64_t before=ec_ops;hits[i]=one_curve(n,sigmas[i],powers,table,stats[i]);ops[i]=ec_ops-before;}
   catch(...){errors[i]=std::current_exception();}
  }
  Z best=0;uint64_t other_ops=0;
  for(unsigned i=0;i<batch;++i){
   if(errors[i])std::rethrow_exception(errors[i]);
   s.curves+=stats[i].curves;s.ecm_pairs+=stats[i].ecm_pairs;s.stage2_hits+=stats[i].stage2_hits;
   curves_completed+=stats[i].curves;curve_ops+=ops[i];stage2_success+=stats[i].stage2_hits;
   if(!on_master[i])other_ops+=ops[i];
   if(!proper(best,n)&&proper(hits[i],n)&&n%hits[i]==0)best=hits[i];
  }
  ec_ops+=other_ops;
  if(proper(best,n)){ecm_ns+=std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now()-start).count();return best;}
  begin+=batch;
 }
 ecm_ns+=std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now()-start).count();return 0;
}
}
