#if defined(__AVX2__)
#include <immintrin.h>
#endif
#include "sparse_matrix.hpp"
#include "siqs_yield.hpp"
#ifdef CAFA_CORE_IV
#include "c4_simd.hpp"
#include "c4_cache.hpp"
#endif
#ifdef CAFA_CORE_III
#include "c3_profile.hpp"
#endif
#ifdef CAFA_CORE_III_NEXT
#include "c3_next.hpp"
#ifdef CAFA_CORE_III_FAST
#include "c3_fast.hpp"
#include "c3_filter.hpp"
#include "c3_pipeline.hpp"
#ifdef CAFA_CORE_III_PERIODIC
#include "c3_periodic.hpp"
#ifdef CAFA_CORE_III_MATH
#include "c3_math.hpp"
#ifdef CAFA_CORE_III_LP
#include "c3_large_prime.hpp"
#endif
#endif
#endif
#endif
#ifdef CAFA_HAVE_BLANCZOS
#include "c3_lanczos_bridge.hpp"
#endif
#endif
#ifdef CAFA_CORE_II
#include <immintrin.h>
// Conservative candidate screening: use the same exponent bound as the scalar path.
// The scalar logarithm check and exact division are retained for survivors.
template<class Score> __attribute__((target("avx2"))) static std::vector<unsigned> c2_screen_avx2(const Score* logs,unsigned len,int M,double a,double b,double c,float tolerance){
 std::vector<unsigned> out;out.reserve(len/32);
 const __m256d aa=_mm256_set1_pd(a), bb=_mm256_set1_pd(2*b), cc=_mm256_set1_pd(c), one=_mm256_set1_pd(1.), negzero=_mm256_set1_pd(-0.), log2=_mm256_set1_pd(0.6931471805599453094), eps=_mm256_set1_pd(1e-5), bias=_mm256_set1_pd(1023.);
 const __m256i emask=_mm256_set1_epi64x(2047);const __m128 tol=_mm_set1_ps(tolerance);
 unsigned i=0;for(;i+4<=len;i+=4){double x0=double(long(i)-M);__m256d x=_mm256_set_pd(x0+3,x0+2,x0+1,x0);
 __m256d q=_mm256_andnot_pd(negzero,_mm256_add_pd(_mm256_mul_pd(_mm256_add_pd(_mm256_mul_pd(aa,x),bb),x),cc));
 __m256i ex=_mm256_and_si256(_mm256_srli_epi64(_mm256_castpd_si256(q),52),emask);
 __m256i packed=_mm256_permutevar8x32_epi32(ex,_mm256_setr_epi32(0,2,4,6,0,0,0,0));
 __m256d exponent=_mm256_sub_pd(_mm256_cvtepi32_pd(_mm256_castsi256_si128(packed)),bias);
 __m128 lv;
#ifdef CAFA_CORE_III_NEXT
 if constexpr(std::is_same_v<Score,uint16_t>){lv=_mm_add_ps(_mm_mul_ps(_mm_cvtepi32_ps(_mm_cvtepu16_epi32(_mm_loadl_epi64(reinterpret_cast<const __m128i*>(logs+i)))),_mm_set1_ps(1.f/c3::scale)),_mm_set1_ps(0.002f));}else
#endif
 lv=_mm_loadu_ps(logs+i);
 __m256d score=_mm256_add_pd(_mm256_cvtps_pd(_mm_add_ps(lv,tol)),eps);
 unsigned keep=unsigned(~_mm256_movemask_pd(_mm256_and_pd(_mm256_cmp_pd(score,_mm256_mul_pd(exponent,log2),_CMP_LT_OQ),_mm256_cmp_pd(q,one,_CMP_GT_OQ))))&15;
 while(keep){unsigned bit=__builtin_ctz(keep);out.push_back(i+bit);keep&=keep-1;}
 }
 for(;i<len;++i)out.push_back(i);return out;
}
static unsigned c2_inverse(unsigned a,unsigned p){int64_t r=p,nr=a,t=0,nt=1;while(nr){int64_t q=r/nr,rr=r-q*nr,tt=t-q*nt;r=nr;nr=rr;t=nt;nt=tt;}if(r!=1)throw std::runtime_error("SIQS inverse requires coprime operands");t%=int64_t(p);if(t<0)t+=p;return unsigned(t);}
#endif
Z siqs_resumable(const Z& original,uint64_t maxpos,unsigned bound,QSStats&s,bool partial,bool double_lp=false,SIQSYieldMonitor* monitor=nullptr){
#ifdef CAFA_CORE_III
 c3::Timer setup_timer(c3::totals,c3::setup);
#endif
 #ifdef CAFA_CORE_II
 const bool enhanced=width(original)>144;
#else
 const bool enhanced=width(original)>160;
#endif
 unsigned flags=enhanced?setting("CAFA_OPT",1):0;
#ifdef CAFA_CORE_III_MATH
 const bool math_size=width(original)>=192;
 if(math_size&&c3::two_powers)flags|=8u;
#endif
 const bool sparse=enhanced && (flags&32);
 if(!enhanced || !double_lp || !partial || (flags&~43u))throw std::invalid_argument("resumable collector requires >160 bits, double LP and partial relations, no CAFA_OPT bits 4/16");
 unsigned multiplier=(flags&1)?choose_multiplier(original):1; Z n=original*multiplier;

 if(n%2==0)return 2;
 Z sq;mpz_sqrt(sq.get_mpz_t(),n.get_mpz_t());if(sq*sq==n){Z g=gcdz(sq,original);return proper(g,original)?g:Z(0);}
 std::vector<bool> prime(bound+1,true);prime[0]=prime[1]=false;std::vector<QPrime> fb;
 for(unsigned p=2;p<=bound;++p)if(prime[p]){if(uint64_t(p)*p<=bound)for(unsigned j=p*p;j<=bound;j+=p)prime[j]=false;
 unsigned nm=smod(n,p),r=0;if(!nm && smod(original,p)==0)return Z(p);
 if(p==2)r=nm;else{if(!nm)r=0;else {if(spow(nm,(p-1)/2,p)!=1)continue;if(p%4==3)r=spow(nm,(p+1)/4,p);else{unsigned q=p-1,t=0;while(!(q&1)){q>>=1;++t;}unsigned z=2;while(spow(z,(p-1)/2,p)!=p-1)++z;unsigned c=spow(z,q,p),x=spow(nm,(q+1)/2,p),a=spow(nm,q,p),k=t;while(a!=1){unsigned i=0,v=a;while(v!=1){v=uint64_t(v)*v%p;++i;}unsigned b=spow(c,1u<<(k-i-1),p);x=uint64_t(x)*b%p;c=uint64_t(b)*b%p;a=uint64_t(a)*c%p;k=i;}r=x;}}}
 fb.push_back({p,r,(p-r)%p,float(std::log(double(p)))});}
 const unsigned F=fb.size();HybridGF2 matrix(F+1,setting("CAFA_SPARSE_MATRIX",0)!=0); struct MatrixReport{HybridGF2& m;~MatrixReport(){if(std::getenv("CAFA_MATRIX_STATS"))std::cerr<<"matrix "<<m.sparse_pivots<<" "<<m.dense_pivots<<" "<<m.sparse_xors<<" "<<m.dense_xors<<"\n";}} report{matrix};std::vector<QRel> rels;std::unordered_map<unsigned long,QRel> pending; LPForest forest; if(width(n)>160){forest.vertex_cap=2000000;forest.edge_cap=1500000;}
 auto parity_vector=[&](const QRel&rel)->Z{Z v=0;if(sparse){if(rel.parity!=0)mpz_setbit(v.get_mpz_t(),F);for(auto [j,e]:rel.exp)if(e&1)mpz_combit(v.get_mpz_t(),j);}else v=rel.parity;return v;};
 auto recover=[&](const Z&dep)->Z{
 ++s.dependencies;Z X=1,Y=1;std::vector<unsigned> ex(F);for(mp_bitcnt_t i=mpz_scan1(dep.get_mpz_t(),0);i<rels.size();i=mpz_scan1(dep.get_mpz_t(),i+1)){const auto&r=rels[i];X=X*r.x%n;Y=Y*r.extra%n;for(auto [k,e]:r.exp)ex[k]+=e;}for(unsigned k=0;k<F;++k){if(ex[k]&1)throw std::runtime_error("SIQS parity error");if(ex[k]){Z a=fb[k].p,b;mpz_powm_ui(b.get_mpz_t(),a.get_mpz_t(),ex[k]/2,n.get_mpz_t());Y=Y*b%n;}}
 if((X*X-Y*Y)%n!=0)throw std::runtime_error("SIQS congruence error");Z g=gcdz(X-Y,original);if(!proper(g,original))g=gcdz(X+Y,original);if(proper(g,original)){++s.hits;return g;}return 0;};
 #if defined(CAFA_CORE_III_NEXT) && defined(CAFA_HAVE_BLANCZOS)
 bool deferred=c3::use_lanczos&&sparse&&width(original)>=192;
 std::vector<std::vector<unsigned>> columns;
#ifdef CAFA_CORE_III_FAST
 std::vector<unsigned char> seen_row(F+1);unsigned active_rows=0;
#endif
 auto run_lanczos=[&](bool probe=false)->Z{
#ifdef CAFA_CORE_III_MATH
  if(probe)++c3::filter_probes;else ++c3::lanczos_calls;
#else
  (void)probe;++c3::lanczos_calls;
#endif
  auto start=std::chrono::steady_clock::now();
  #ifdef CAFA_CORE_III_FAST
  auto f=c3::contract(F+1,columns,c3::structured);
  c3::filtered_rows=f.rows;c3::filtered_cols=f.groups.size();c3::filtered_nonzeros=f.coords.size()/2;
  std::vector<uint64_t> masks(f.groups.size());
  std::vector<unsigned char> nonzero(f.groups.size());for(size_t j=1;j<f.coords.size();j+=2)nonzero[f.coords[j]]=1;
  // Directly test zero columns, including those exposed by contraction.
  for(unsigned j=0;j<f.groups.size();++j)if(!nonzero[j]){
   Z dep=0,check=0;for(unsigned id:f.groups[j]){mpz_combit(dep.get_mpz_t(),id);for(unsigned r:columns[id])mpz_combit(check.get_mpz_t(),r);}
   if(dep==0||check!=0)continue;
   Z g=recover(dep);if(proper(g,original)){++c3::lanczos_valid;c3::lanczos_ns+=std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now()-start).count();return g;}
  }
  unsigned count=0;
  // The external solver ignores structurally zero columns. Compact them
  // explicitly so its 64-column surplus is measured on nonzero columns.
  std::vector<unsigned> live_map,reverse_map(f.groups.size());
  for(unsigned j=0;j<f.groups.size();++j)if(nonzero[j]){reverse_map[j]=live_map.size();live_map.push_back(j);}
  if(f.rows&&live_map.size()>=uint64_t(f.rows)+64){
#ifdef CAFA_CORE_III_MATH
   if(probe)++c3::lanczos_calls;
#endif
   for(size_t j=1;j<f.coords.size();j+=2)f.coords[j]=reverse_map[f.coords[j]];
   std::vector<uint64_t> compact(live_map.size());
   count=c3::solve_external(f.coords,f.rows,compact,c3::lanczos_threads?c3::lanczos_threads:setting("CAFA_COLLECT_THREADS",1));
   for(unsigned j=0;j<live_map.size();++j)masks[live_map[j]]=compact[j];
#else
  auto f=c3::filter(F+1,columns);
  std::vector<uint64_t> masks(f.originals.size());
  unsigned count=0;
  if(f.rows&&f.originals.size()>=uint64_t(f.rows)+64){
   count=c3::solve_external(f.coords,f.rows,masks,setting("CAFA_COLLECT_THREADS",1));
#endif
   count=std::min(count,64u);
  }
  c3::lanczos_ns+=std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now()-start).count();
  // Independently verify every dependency against the original unfiltered matrix.
  for(unsigned bit=0;bit<count;++bit){Z dep=0,check=0;for(unsigned j=0;j<masks.size();++j)if((masks[j]>>bit)&1){
#ifdef CAFA_CORE_III_FAST
   for(unsigned id:f.groups[j]){mpz_combit(dep.get_mpz_t(),id);for(unsigned r:columns[id])mpz_combit(check.get_mpz_t(),r);}
#else
   unsigned id=f.originals[j];mpz_setbit(dep.get_mpz_t(),id);for(unsigned r:columns[id])mpz_combit(check.get_mpz_t(),r);
#endif
}
   if(dep==0||check!=0)continue;++c3::lanczos_valid;Z g=recover(dep);if(proper(g,original))return g;
  }
  return 0;
 };
 auto finish_deferred=[&]()->Z{
  if(!deferred||(monitor&&monitor->pilot_only))return 0;deferred=false;++c3::lanczos_fallbacks;
  for(unsigned i=0;i<rels.size();++i){Z dep=0;mpz_setbit(dep.get_mpz_t(),i);if(matrix.reduce(parity_vector(rels[i]),dep)){Z g=recover(dep);if(proper(g,original))return g;}}
  return 0;
 };
#else
 auto finish_deferred=[]()->Z{return 0;};
#endif
 auto submit=[&](QRel rel)->Z{++s.relations;Z v=parity_vector(rel),dep=0;mpz_setbit(dep.get_mpz_t(),rels.size());rels.push_back(std::move(rel));
#if defined(CAFA_CORE_III_NEXT) && defined(CAFA_HAVE_BLANCZOS)
  if(deferred){std::vector<unsigned> col;for(mp_bitcnt_t i=mpz_scan1(v.get_mpz_t(),0);i<F+1;i=mpz_scan1(v.get_mpz_t(),i+1))col.push_back(i);
#ifdef CAFA_CORE_III_FAST
   for(unsigned r:col)if(!seen_row[r]){seen_row[r]=1;++active_rows;}
#endif
   columns.push_back(std::move(col));
   if(v==0){Z g=recover(dep);if(proper(g,original))return g;}
   // Pilot collection must not trigger full matrix solving or Gaussian fallback.
   if(monitor&&monitor->pilot_only)return 0;
   #ifdef CAFA_CORE_III_MATH
   // Probe the actual singleton/degree-two filtered core before the
   // conservative active-row target. An unsuccessful probe is NOT a
   // reason to switch to Gaussian or to stop collecting.
   if(math_size&&c3::filter_probe&&c3::early_lanczos&&rels.size()>=uint64_t(F)*85/100&&rels.size()%512==0&&rels.size()<uint64_t(active_rows)+64){
    Z g=run_lanczos(true);if(proper(g,original)){++c3::early_probe_hits;return g;}
   }
#endif
   if(rels.size()>=uint64_t(
#ifdef CAFA_CORE_III_FAST
      c3::early_lanczos?active_rows:F+1
#else
      F+1
#endif
      )+64){Z g=run_lanczos();if(proper(g,original))return g;return finish_deferred();}
   return 0;
  }
#endif
  if(!matrix.reduce(std::move(v),dep))return 0;return recover(dep);
 };
 const bool large=enhanced;const int M=large?int(setting("CAFA_M",65536)):32768; if(M<4096||M>524288)throw std::invalid_argument("M out of range");const unsigned long lpmax=partial?uint64_t(bound)*(large?setting("CAFA_SINGLE_LP",64):64):1;const U dblmax=U(bound)*(large?setting("CAFA_LP",32):8), maxco=dblmax*dblmax;float tolerance=double_lp?std::log(double(maxco))+1.0f+(flags?double(setting("CAFA_SLACK",0))/4:0):std::log(double(lpmax))+5.0f;
 #ifdef CAFA_CORE_III_FAST
 tolerance+=float(c3::score_bias_quarters)*0.25f;
#endif
#ifdef CAFA_CORE_III_LP
 const bool triple_active=math_size&&c3::triple_large_prime&&bound>=32768;
 const U triple_upper=U(bound)*c3::triple_span;
 const W triple_min_w=W(bound)*bound*bound;
 const U triple_min=triple_min_w>UINT64_MAX?UINT64_MAX:U(triple_min_w);
 const U triple_cap=U(std::min<W>(triple_min_w*c3::triple_span,UINT64_MAX));
 const U cofactor_cap=triple_active?std::max(maxco,triple_cap):maxco;
 if(triple_active)tolerance+=float(std::log(double(cofactor_cap)/double(maxco)));
 c3::LPBasis<QRel> lp_basis(c3::lp_width_cap);
#endif
 double target=sq.get_d()*sqrt(2.)/M;
 double prime_target=8000.;
#ifdef CAFA_CORE_IV
 if(c4::balanced_sieve&&width(original)>=240&&width(original)<=320)prime_target=c4::poly_prime_target;
#endif
 int k=std::clamp(int(std::ceil(std::log(target)/std::log(prime_target))),2,12);double ideal=pow(target,1./k);std::vector<unsigned> pool;for(unsigned i=1;i<F;++i)if(fb[i].r1!=0&&fb[i].p>=ideal*.50&&fb[i].p<=ideal*2.)pool.push_back(i);if(pool.size()<unsigned(k))return 0;
 std::mt19937_64 rng(n.get_ui()^0x97f84b23ULL);std::set<std::vector<unsigned>> used;uint64_t done=0;
 const unsigned block=2*M;maxpos=maxpos/block*block;
 if(monitor)monitor->begin(F,maxpos);
 const unsigned bucket_size=setting("CAFA_BUCKET",0); if(bucket_size && (bucket_size<1024 || bucket_size>65536 || (bucket_size&(bucket_size-1))))throw std::invalid_argument("bucket size must be power of two 1024..65536");
 const unsigned accum=setting("CAFA_ACCUM",0); if(accum>3)throw std::invalid_argument("CAFA_ACCUM 0..3");
#ifdef CAFA_CORE_IV
 // Estimate each bucket's hit count once per factor base, not per polynomial.
 const bool cache_path=c4::cache_sieve&&bucket_size&&accum!=2;
 const c4::PackedHits packed_layout(cache_path?bucket_size:0,F);
 double bucket_density=0;
 if(cache_path)for(const auto& q:fb)if(q.p>=bucket_size)bucket_density+=2.0/q.p;
 const unsigned reserve_hits=unsigned(bucket_density*bucket_size*1.15)+32;
#endif
 std::vector<unsigned> mmod(F);for(unsigned j=0;j<F;++j)mmod[j]=M%fb[j].p;
 #ifdef CAFA_CORE_III
 std::vector<uint32_t> reciprocals(F);for(unsigned j=0;j<F;++j)reciprocals[j]=c3::reciprocal(fb[j].p);
#ifdef CAFA_CORE_III_NEXT
 std::vector<uint16_t> integer_weights(F);for(unsigned j=0;j<F;++j)integer_weights[j]=c3::weight<uint16_t>(fb[j].logp);
#endif
#endif
 #ifdef CAFA_CORE_III_FAST
 std::vector<unsigned> prime_values(F);for(unsigned j=0;j<F;++j)prime_values[j]=fb[j].p;
#endif
 const unsigned workers=setting("CAFA_COLLECT_THREADS",1);if(workers<1||workers>64)throw std::invalid_argument("collector threads 1..64");
 std::ostringstream config;config<<"CAFA-COLLECT-v1 "<<original<<' '<<multiplier<<' '<<bound<<' '<<flags<<' '<<M<<' '<<lpmax<<' '<<dblmax<<' '<<setting("CAFA_SLACK",0);
 #ifdef CAFA_CORE_III_NEXT
 config<<" c3-next "<<c3::integer_sieve;
#ifdef CAFA_CORE_III_FAST
 config<<" fast "<<c3::scale<<' '<<c3::score_bias_quarters;
#ifdef CAFA_CORE_III_MATH
 config<<" math "<<c3::family_trials<<' '<<c3::dlp_effort<<' '<<c3::fast_cofactor;
#endif
#endif
#endif
 RelationJournal journal(std::getenv("CAFA_CHECKPOINT"),config.str(),original);
 struct Job {Z A,B,C;std::vector<unsigned> ids,r1,r2;unsigned len;uint64_t seq;};
 struct Event {U p=0,q=0;uint64_t splits=0;QRel rel;
#ifdef CAFA_CORE_III_LP
 U third=0;
#endif
 };
 auto merge_event=[&](Event& e)->Z{
  if(e.p==0)return submit(std::move(e.rel));
  if(e.p!=1)++s.dlp_edges;
#ifdef CAFA_CORE_III_LP
  if(triple_active){
   std::vector<uint64_t> primes{e.p,e.q};if(e.third){primes.push_back(e.third);++c3::triple_seen;}
   auto cancel=[&](QRel& rel,uint64_t p){rel.extra=rel.extra*static_cast<unsigned long>(p)%n;};
   auto combine=[&](QRel& rel,const QRel& rhs){
    if(rel.exp.size()+rhs.exp.size()>4096)return false;
    rel.x=rel.x*rhs.x%n;rel.extra=rel.extra*rhs.extra%n;rel.parity^=rhs.parity;
    rel.exp.insert(rel.exp.end(),rhs.exp.begin(),rhs.exp.end());++c3::lp_reductions;return true;
   };
   auto status=lp_basis.reduce(std::move(primes),e.rel,cancel,combine);
   if(status==c3::LPStatus::dependency){++c3::lp_dependencies;++s.pairs;return submit(std::move(e.rel));}
   if(status==c3::LPStatus::stored)++c3::lp_stored;else ++c3::lp_dropped;
   return 0;
  }
#endif
  return forest.insert(e.p,e.q,std::move(e.rel),n,s,submit);
 };
 struct Result {uint64_t candidates=0,tail_splits=0;std::vector<Event> events;
#ifdef CAFA_CORE_III
 c3::Times times{};
#endif
 };
#ifdef CAFA_CORE_III
 setup_timer.stop();
#endif
 auto collect_impl=[&]<class Score,bool PlainAdd=false>(const Job&job)->Result{
 const auto& [A,B,C,ids,r1,r2,len,seq]=job;Result result;
#ifdef CAFA_CORE_III
 c3::Timer sieve_timer(result.times,c3::sieve);
#endif

std::vector<Score> logs(len,0);std::vector<unsigned> starts1(F),starts2(F);for(unsigned j=0;j<F;++j){unsigned p=fb[j].p;if(accum){unsigned a=r1[j]+mmod[j],b=r2[j]+mmod[j];starts1[j]=a>=p?a-p:a;starts2[j]=b>=p?b-p:b;}else{starts1[j]=(r1[j]+M%p)%p;starts2[j]=(r2[j]+M%p)%p;}}auto visit=[&](unsigned j,auto fun){unsigned p=fb[j].p;for(unsigned r:{starts1[j],starts2[j]}){for(unsigned i=r;i<len;i+=p)fun(i);if(r1[j]==r2[j])break;}};
 struct Hit {unsigned pos,j;}; std::vector<std::vector<Hit>> buckets;
 unsigned cut=F;const bool use_bucket=bucket_size && accum!=2;
#ifdef CAFA_CORE_IV
#ifdef CAFA_CORE_III_NEXT
 const bool hybrid=cache_path&&std::is_same_v<Score,uint16_t>&&c3::cache_blocked;
#else
 const bool hybrid=false;
#endif
 const bool compact=hybrid&&packed_layout.enabled();
 std::vector<std::vector<uint32_t>> packed_buckets;
#endif
 if(use_bucket){cut=std::lower_bound(fb.begin(),fb.end(),bucket_size,[](const QPrime &q,unsigned p){return q.p<p;})-fb.begin(); 
#ifdef CAFA_CORE_IV
 if(compact)packed_buckets.resize((len+bucket_size-1)/bucket_size);else
#endif
 buckets.resize((len+bucket_size-1)/bucket_size);}
 auto weight_at=[&](unsigned j)->Score{
#ifdef CAFA_CORE_III_NEXT
 if constexpr(std::is_same_v<Score,uint16_t>)return integer_weights[j];else return fb[j].logp;
#else
 return fb[j].logp;
#endif
 };
 auto inc=[&](unsigned i,Score w){
#ifdef CAFA_CORE_III_NEXT
 if constexpr(PlainAdd)logs[i]+=w;else c3::accumulate(logs[i],w);
#else
 logs[i]+=w;
#endif
 };
 unsigned first_prime=0;
#ifdef CAFA_CORE_III_PERIODIC
 if constexpr(std::is_same_v<Score,uint16_t>){
  if(c3::periodic_wheel)first_prime=c3::wheel_fill(logs.data(),len,prime_values,starts1,starts2,integer_weights,c3::wheel_prime);
 }
#endif
#ifdef CAFA_CORE_IV
  if constexpr(std::is_same_v<Score,uint16_t>){
   const auto kernel=c4::active_kernel();
   if(!hybrid&&kernel!=c4::SieveKernel::scalar){
    // Do not re-mark primes covered by the periodic wheel.
    for(;first_prime<cut&&fb[first_prime].p<=c4::simd_prime;++first_prime){
     const unsigned j=first_prime;
     c4::mark<PlainAdd>(kernel,logs.data(),len,fb[j].p,starts1[j],starts2[j],weight_at(j));
    }
   }
  }
#endif
 auto add=[&](unsigned j){unsigned p=fb[j].p;Score w=weight_at(j);for(unsigned r:{starts1[j],starts2[j]}){unsigned i=r;if(accum && p<len/4){for(;i+3*p<len;i+=4*p){inc(i,w);inc(i+p,w);inc(i+2*p,w);inc(i+3*p,w);}}for(;i<len;i+=p)inc(i,w);if(r1[j]==r2[j])break;}};
 auto fill_buckets=[&](){
#ifdef CAFA_CORE_IV
 if(compact){
  for(auto& v:packed_buckets)v.reserve(reserve_hits);
  for(unsigned j=cut;j<F;++j)visit(j,[&](unsigned i){packed_buckets[i/bucket_size].push_back(packed_layout.encode(i,j));});
  return;
 }
 if(hybrid)for(auto& v:buckets)v.reserve(reserve_hits);
#endif
 if(accum==3){for(auto&v:buckets)v.reserve((F-cut)*2ull*bucket_size/len/4+128);}
 for(unsigned j=cut;j<F;++j)visit(j,[&](unsigned i){buckets[i/bucket_size].push_back({i,j});});};
 auto visit_bucket=[&](unsigned bid,auto fn){
#ifdef CAFA_CORE_IV
 if(compact){const unsigned lo=bid*bucket_size;
  for(uint32_t h:packed_buckets[bid])fn(lo+packed_layout.offset(h),packed_layout.index(h));
  return;
 }
#endif
 for(auto h:buckets[bid])fn(h.pos,h.j);
 };
 auto visit_all_buckets=[&](auto fn){
#ifdef CAFA_CORE_IV
 if(compact){for(unsigned bid=0;bid<packed_buckets.size();++bid)visit_bucket(bid,fn);return;}
#endif
 for(unsigned bid=0;bid<buckets.size();++bid)visit_bucket(bid,fn);
 };
 bool blocked=false;
#ifdef CAFA_CORE_III_NEXT
 if constexpr(std::is_same_v<Score,uint16_t>){
  if(c3::cache_blocked&&use_bucket){
   blocked=true;fill_buckets();
#ifdef CAFA_CORE_IV
   if(hybrid){
    std::vector<c4::DirectMark> marks;marks.reserve(cut-first_prime);
    unsigned split=0;
    for(unsigned j=first_prime;j<cut;++j){
     marks.push_back({fb[j].p,starts1[j],starts2[j],weight_at(j),r1[j]!=r2[j]});
     if(fb[j].p<=c4::cache_small_prime)++split;
    }
    for(unsigned lo=0,bid=0;lo<len;lo+=bucket_size,++bid){
     const unsigned hi=std::min(len,lo+bucket_size);
     c4::mark_cache_block<PlainAdd>(logs.data(),lo,hi,c4::cache_inner,marks,split);
     visit_bucket(bid,[&](unsigned pos,unsigned j){inc(pos,weight_at(j));});
    }
   }else
#endif
   {
   std::vector<unsigned> next1(starts1.begin(),starts1.begin()+cut),next2(starts2.begin(),starts2.begin()+cut);
   for(unsigned lo=0,bid=0;lo<len;lo+=bucket_size,++bid){
    unsigned hi=std::min(len,lo+bucket_size);
    for(unsigned j=first_prime;j<cut;++j){
     unsigned p=fb[j].p;Score w=weight_at(j);
     auto advance=[&](unsigned& start){unsigned i=start;for(;i+3*p<hi;i+=4*p){inc(i,w);inc(i+p,w);inc(i+2*p,w);inc(i+3*p,w);}for(;i<hi;i+=p)inc(i,w);start=i;};
     advance(next1[j]);if(r1[j]!=r2[j])advance(next2[j]);
    }
    visit_bucket(bid,[&](unsigned pos,unsigned j){inc(pos,weight_at(j));});
   }
   }
  }
 }
#endif
 if(!blocked){
  if(accum){for(unsigned j=first_prime;j<cut;++j)add(j);}else for(unsigned j=first_prime;j<cut;++j)visit(j,[&](unsigned i){inc(i,weight_at(j));});
  if(use_bucket){fill_buckets();visit_all_buckets([&](unsigned pos,unsigned j){inc(pos,weight_at(j));});}
 }

 if(flags&8){ // exact roots for powers of two; A is odd
 uint64_t a=smod(A,65536), b=smod(B,65536),c=smod(C,65536);std::vector<unsigned> roots{r1[0]};for(unsigned mod=2;mod<65536&&!roots.empty();mod*=2){std::vector<unsigned> next;unsigned m=mod*2;for(unsigned r:roots)for(unsigned rr:{r,r+mod})if(((a*rr+2*b)*rr+c)%m==0){next.push_back(rr);for(unsigned i=(rr+M)%m;i<len;i+=m)inc(i,weight_at(0));}roots=std::move(next);}}

 if(large){for(unsigned j=0;j<F&&fb[j].p<=257;++j){unsigned p=fb[j].p;if(p==2)continue;unsigned am=smod(A,p),bm=smod(B,p);
#ifdef CAFA_CORE_III_PERIODIC
 uint64_t lift_a=0,lift_b=0,lift_c=0;
 if(c3::native_lift){
  unsigned maxmod=p;while(maxmod<=uint64_t(len)*4/p)maxmod*=p;
  lift_a=smod(A,maxmod);lift_b=smod(B,maxmod);lift_c=smod(C,maxmod);
 }
#endif
 for(unsigned rr:{r1[j],r2[j]}){unsigned deriv=uint64_t(2)*(uint64_t(am)*rr+bm)%p;if(deriv){unsigned di=spow(deriv,p-2,p);uint64_t mod=p,r=rr;while(mod<=uint64_t(len)*4/p){
#ifdef CAFA_CORE_III_PERIODIC
 if(c3::native_lift)r=c3::lift_step(lift_a,lift_b,lift_c,r,mod,p,di);
 else
#endif
 {Z q=(A*static_cast<unsigned long>(r)+2*B)*static_cast<unsigned long>(r)+C;Z quot=q/static_cast<unsigned long>(mod);if(q%static_cast<unsigned long>(mod)!=0)throw std::runtime_error("lift error");unsigned delta=uint64_t((p-smod(quot,p))%p)*di%p;r+=mod*delta;}mod*=p;for(uint64_t i=(r+M)%mod;i<len;i+=mod)inc(i,weight_at(j));}}if(r1[j]==r2[j])break;}}}
 #ifdef CAFA_CORE_III
 sieve_timer.stop();c3::Timer screen_timer(result.times,c3::screen);
#endif
 double ad=A.get_d(),bd=B.get_d(),cd=C.get_d();std::vector<int> index(len,-1);std::vector<QRel> cand;std::vector<Z> values;
#ifdef CAFA_CORE_II
 std::vector<unsigned> candidate_positions;
#endif
 // Optional AVX2 conservative rejection of four positions per iteration.
#if defined(__AVX2__) && !defined(CAFA_CORE_II)
 unsigned rejected=0;const bool use_simd=setting("CAFA_SIMD",1)!=0;
#endif
#ifdef CAFA_CORE_II
 #ifdef CAFA_C2_SCALAR_SCREEN
 const bool c2_screen=false;
#else
 const bool c2_screen=__builtin_cpu_supports("avx2");
#endif
 const auto survivors=c2_screen?c2_screen_avx2(logs.data(),len,M,ad,bd,cd,tolerance):std::vector<unsigned>{};
 const unsigned total=c2_screen?survivors.size():len;
 for(unsigned ii=0;ii<total;++ii){unsigned i=c2_screen?survivors[ii]:ii;
#else
 for(unsigned i=0;i<len;++i){
#endif
#if defined(__AVX2__) && !defined(CAFA_CORE_II)
 if(use_simd){if((i&3)==0){rejected=0;if(i+4<=len){double x0=double(long(i)-M);__m256d x=_mm256_set_pd(x0+3,x0+2,x0+1,x0);__m256d q=_mm256_add_pd(_mm256_mul_pd(_mm256_add_pd(_mm256_mul_pd(_mm256_set1_pd(ad),x),_mm256_set1_pd(2*bd)),x),_mm256_set1_pd(cd));q=_mm256_andnot_pd(_mm256_set1_pd(-0.0),q);__m256i ex=_mm256_and_si256(_mm256_srli_epi64(_mm256_castpd_si256(q),52),_mm256_set1_epi64x(2047));__m256i packed=_mm256_permutevar8x32_epi32(ex,_mm256_setr_epi32(0,2,4,6,0,0,0,0));__m256d exponent=_mm256_sub_pd(_mm256_cvtepi32_pd(_mm256_castsi256_si128(packed)),_mm256_set1_pd(1023));__m256d score=_mm256_add_pd(_mm256_cvtps_pd(_mm_add_ps(_mm_loadu_ps(logs.data()+i),_mm_set1_ps(tolerance))),_mm256_set1_pd(1e-5));__m256d below=_mm256_cmp_pd(score,_mm256_mul_pd(exponent,_mm256_set1_pd(0.6931471805599453094)),_CMP_LT_OQ);rejected=_mm256_movemask_pd(_mm256_and_pd(below,_mm256_cmp_pd(q,_mm256_set1_pd(1.),_CMP_GT_OQ)));}}if(rejected&(1u<<(i&3)))continue;}
#endif
 long x=long(i)-M;double approx=std::abs((ad*x+2*bd)*x+cd);double score=
#ifdef CAFA_CORE_III_NEXT
 c3::score(logs[i])+tolerance;
#else
 logs[i]+tolerance;
#endif
  if(approx>1.){int exponent=int((std::bit_cast<uint64_t>(approx)>>52)&2047)-1023; if(score+1e-5<exponent*0.6931471805599453094)continue;}bool definitely_above=false;
#ifdef CAFA_CORE_III_PERIODIC
 if(c3::quick_log&&approx>1.&&std::isfinite(approx)){
  int e=int((std::bit_cast<uint64_t>(approx)>>52)&2047)-1023;
  definitely_above=score>(e+1)*0.6931471805599453094+1e-10;
 }
#endif
 if(!definitely_above&&score<std::log(std::max(1.,approx)))continue;Z q=(A*x+2*B)*x+C;if(q==0)continue;QRel r;r.x=A*x+B;r.x%=n;if(r.x<0)r.x+=n;if(q<0){mpz_setbit(r.parity.get_mpz_t(),sparse?0:F);q=-q;}for(auto j:ids){r.exp.emplace_back(j,1);if(!sparse)mpz_combit(r.parity.get_mpz_t(),j);}index[i]=cand.size();
#ifdef CAFA_CORE_II
 candidate_positions.push_back(i);
#endif
 cand.push_back(std::move(r));values.push_back(q);}
 result.candidates=cand.size();
#ifdef CAFA_CORE_III
 screen_timer.stop();if(cand.empty())return result;
 c3::Timer divide_timer(result.times,c3::divide);
#endif
 auto divide_hit=[&](unsigned j,unsigned i){int id=index[i];if(id<0)return;unsigned p=fb[j].p;auto&v=values[id];unsigned e=1;mpz_divexact_ui(v.get_mpz_t(),v.get_mpz_t(),p);while(mpz_divisible_ui_p(v.get_mpz_t(),p)){mpz_divexact_ui(v.get_mpz_t(),v.get_mpz_t(),p);++e;}cand[id].exp.emplace_back(j,e);if(!sparse&&(e&1))mpz_combit(cand[id].parity.get_mpz_t(),j);};
 for(unsigned j=0;j<cut;++j){
#ifdef CAFA_CORE_II
 unsigned p=fb[j].p; if(candidate_positions.size()*3 < len/p){for(unsigned i:candidate_positions){unsigned r=
#ifdef CAFA_CORE_III
 c3::remainder(i,p,reciprocals[j]);
#else
 i%p;
#endif
 if(r==starts1[j]||r==starts2[j])divide_hit(j,i);}continue;}
#endif
 visit(j,[&](unsigned i){divide_hit(j,i);});}
 visit_all_buckets([&](unsigned pos,unsigned j){divide_hit(j,pos);});
 #ifdef CAFA_CORE_III
 divide_timer.stop();c3::Timer classify_timer(result.times,c3::classify);
#endif
 struct Cofactor {U p=0,q=0;bool split=false;
#ifdef CAFA_CORE_III_LP
 U third=0;
#endif
 };
 auto classify=[&](U z){Cofactor out;
#ifdef CAFA_CORE_III_LP
 if(triple_active&&z>maxco){
  if(z<=triple_min||z>triple_cap||::prime<true>(z))return out;
  out.split=true;
  auto factors=c3::triple_split(z,bound,triple_upper,
   [&](U v){return dlp_split(v,c3::dlp_effort);},
   [&](U v){return v<=U(bound)*bound||::prime<true>(v);});
  if(factors[0]){out.p=factors[0];out.q=factors[1];out.third=factors[2];}
  return out;
 }
#endif
 if(z<=1||z>maxco)return out;
#ifdef CAFA_CORE_III_MATH
 // All factors <= bound have been divided out exactly. In the default
 // parameter range lpmax < bound^2: the gap (lpmax,bound^2] is
 // impossible for an admissible single or double-large-prime relation.
 if(math_size&&c3::fast_cofactor){
  U b2=U(bound)*bound;
  if(z<=b2){if(z>bound&&z<=lpmax){out.p=1;out.q=z;}return out;}
  if(z>maxco||::prime<true>(z))return out;
  out.split=true;U p=dlp_split(z,c3::dlp_effort);
  if(p>bound&&p<=dblmax&&z%p==0){U q=z/p;if(q>bound&&q<=dblmax){
   // Under the exact division invariant, a divisor of z in
   // (bound,bound^2] is prime. For larger user-selected bounds retain
   // the deterministic primality test. Every resulting dependency
   // is independently checked by square congruence and exact gcd.
   if((p<=b2||::prime<true>(p))&&(q<=b2||::prime<true>(q))){out.p=p;out.q=q;}
  }}
  return out;
 }
#endif
 bool isprime=z<=U(bound)*bound || ::prime<true>(z);if(z<=lpmax&&isprime){out.p=1;out.q=z;}else if(z>U(bound)*bound&&!isprime){out.split=true;U p=dlp_split(z
#ifdef CAFA_CORE_III_MATH
 ,c3::dlp_effort
#endif
 );if(p>bound&&p<=dblmax&&z%p==0){U q=z/p;if(q>bound&&q<=dblmax&&::prime<true>(p)&&::prime<true>(q)){out.p=p;out.q=q;}}}return out;};
 uint64_t splits=0;
 // Batch exact unsigned cofactor range screening; splitting stays scalar.
 unsigned mask=0; U zs[4]{};
#if defined(__AVX2__)
 const bool co_simd=setting("CAFA_CO_SIMD",0)!=0;
#else
 const bool co_simd=false;
#endif
 for(unsigned i=0;i<cand.size();++i){auto&v=values[i];
#if defined(__AVX2__)
 if(co_simd && (i&3)==0){for(unsigned j=0;j<4;++j)zs[j]=i+j<values.size()&&mpz_fits_ulong_p(values[i+j].get_mpz_t())?values[i+j].get_ui():0;
  const __m256i sign=_mm256_set1_epi64x(INT64_MIN), a=_mm256_xor_si256(_mm256_loadu_si256(reinterpret_cast<const __m256i*>(zs)),sign);
  const __m256i hi=_mm256_xor_si256(_mm256_set1_epi64x(static_cast<long long>(
#ifdef CAFA_CORE_III_LP
 cofactor_cap
#else
 maxco
#endif
 )),sign),lo=_mm256_xor_si256(_mm256_set1_epi64x(1),sign);
  mask=unsigned(_mm256_movemask_pd(_mm256_castsi256_pd(_mm256_andnot_si256(_mm256_cmpgt_epi64(a,hi),_mm256_cmpgt_epi64(a,lo)))));}
#endif
 if(v==1){result.events.push_back({0,0,splits,std::move(cand[i])});splits=0;}else{Cofactor c;if(co_simd){if(mask&(1u<<(i&3)))c=classify(zs[i&3]);}else if(v>1&&v<=
#ifdef CAFA_CORE_III_LP
 cofactor_cap
#else
 maxco
#endif
 )c=classify(v.get_ui());splits+=c.split;if(c.p){result.events.push_back({c.p,c.q,splits,std::move(cand[i])});
#ifdef CAFA_CORE_III_LP
 result.events.back().third=c.third;
#endif
 splits=0;}}}
 result.tail_splits=splits;
#ifdef CAFA_CORE_III
 classify_timer.stop();
#endif
 return result;};
 auto collect=[&](const Job&job)->Result{
#ifdef CAFA_CORE_III_NEXT
 if(c3::integer_sieve){
#ifdef CAFA_CORE_III_PERIODIC
  if(c3::bounded_add
#ifndef CAFA_CORE_III_MATH
     &&!(flags&8)
#endif
  ){
   // Bound |Q(x)| uniformly for x in [-M,M). At zero Q is
   // discarded anyway. All other marks correspond to real divisors.
   Z limit=abs(job.A)*M*M+2*abs(job.B)*M+abs(job.C);
   if(c3::safe_score_bound(width(limit),c3::scale))return collect_impl.template operator()<uint16_t,true>(job);
  }
#endif
  return collect_impl.template operator()<uint16_t>(job);
 }
#endif
 return collect_impl.template operator()<float>(job);
 };
 auto encode=[&](const Job&j,const Result&r){std::ostringstream out;out<<j.seq<<' '<<j.A<<' '<<j.B<<' '<<j.C<<' '<<j.len<<' '<<r.candidates<<' '<<r.tail_splits<<' '<<r.events.size()<<'\n';for(const auto&e:r.events){out<<e.p<<' '<<e.q<<' '<<e.splits<<' '<<e.rel.x<<' '<<e.rel.parity<<' '<<e.rel.exp.size();for(auto [a,b]:e.rel.exp)out<<' '<<a<<' '<<b;out<<'\n';}return out.str();};
 auto decode=[&](const Job&j,const std::string&data){std::istringstream in(data);Result r;uint64_t seq;Z a,b,c;unsigned len;size_t count;if(!(in>>seq>>a>>b>>c>>len>>r.candidates>>r.tail_splits>>count)||seq!=j.seq||a!=j.A||b!=j.B||c!=j.C||len!=j.len||count>r.candidates||r.candidates>len||r.tail_splits>r.candidates)throw std::runtime_error("checkpoint block header mismatch");uint64_t splits=r.tail_splits;for(size_t i=0;i<count;++i){Event e;size_t sz;if(!(in>>e.p>>e.q>>e.splits>>e.rel.x>>e.rel.parity>>sz)||sz>F+12||e.rel.x<0||e.rel.x>=n||e.rel.parity<0||width(e.rel.parity)>F+1||e.splits>r.candidates)throw std::runtime_error("checkpoint relation invalid");if((e.p==0)!=(e.q==0)||e.q>std::max<U>(lpmax,dblmax)||e.p>dblmax)throw std::runtime_error("checkpoint cofactor invalid");for(size_t t=0;t<sz;++t){unsigned idx,exp;if(!(in>>idx>>exp)||idx>=F||!exp||exp>512)throw std::runtime_error("checkpoint exponent invalid");e.rel.exp.emplace_back(idx,exp);}splits+=e.splits;r.events.push_back(std::move(e));}std::string junk;if(in>>junk||splits>r.candidates)throw std::runtime_error("checkpoint trailing data");return r;};
 std::vector<Job> jobs;bool limit=false;
 auto flush=[&]()->Z{if(jobs.empty())return 0;std::vector<Result> results(jobs.size());std::vector<std::exception_ptr> errors(jobs.size());std::vector<unsigned char> replay(jobs.size());
#ifdef CAFA_CORE_III
 c3::Timer collect_timer(c3::totals,c3::collect_wall);
#endif
 #pragma omp parallel for schedule(dynamic,1) num_threads(workers) if(workers>1)
 for(int i=0;i<int(jobs.size());++i){try{auto&j=jobs[i];std::string data;if(journal.load(j.seq,data)){results[i]=decode(j,data);replay[i]=1;}else{results[i]=collect(j);if(journal.active())journal.save(j.seq,encode(j,results[i]));}}catch(...){errors[i]=std::current_exception();}}
 for(auto&e:errors)if(e)std::rethrow_exception(e);
#ifdef CAFA_CORE_III
 collect_timer.stop();if(c3::profile){for(size_t i=0;i<results.size();++i){c3::add(results[i].times);++c3::jobs;c3::replayed+=replay[i];}}
 c3::Timer merge_timer(c3::totals,c3::merge);
#endif
 bool count_batch=monitor!=nullptr;
#ifdef CAFA_CORE_III_NEXT
 count_batch=true;
#endif
 if(count_batch)for(const auto&j:jobs)s.positions+=j.len;
 for(size_t i=0;i<jobs.size();++i){auto&r=results[i];journal.note(replay[i],jobs[i].len);if(!count_batch)s.positions+=jobs[i].len;s.candidates+=r.candidates;for(auto&e:r.events){s.dlp_splits+=e.splits;Z g=merge_event(e);if(proper(g,original))return g;if(rels.size()>F+1500){limit=true;return 0;}}s.dlp_splits+=r.tail_splits;}jobs.clear();if(monitor&&monitor->observe(done,rels.size()))limit=true;return 0;};
 #ifdef CAFA_CORE_III_FAST
 // Main thread generates polynomial jobs and merges ordered results.
 // Persistent collectors continue running during both serial stages.
 using Packet=std::pair<Result,bool>;
 struct Pending{std::future<Packet> future;unsigned len;};
 std::deque<Pending> waiting;
 const bool pipelined=c3::pipeline&&workers>1&&!journal.active();
 std::unique_ptr<c3::Pool<Packet>> collector;
 if(pipelined)collector=std::make_unique<c3::Pool<Packet>>(workers-1);
 uint64_t merged_positions=0;
 auto drain_one=[&](bool discard)->Z{
  if(waiting.empty())return 0;
  c3::Timer wait_timer(c3::totals,c3::collect_wall);
  auto packet=waiting.front().future.get();unsigned len=waiting.front().len;waiting.pop_front();wait_timer.stop();
  auto& r=packet.first;if(c3::profile){c3::add(r.times);++c3::jobs;c3::replayed+=packet.second;}
  if(discard){++c3::discarded_jobs;return 0;}
  c3::Timer merge_timer(c3::totals,c3::merge);
  merged_positions+=len;s.candidates+=r.candidates;
  for(auto&e:r.events){s.dlp_splits+=e.splits;Z g=merge_event(e);if(proper(g,original))return g;if(rels.size()>F+1500){limit=true;return 0;}}
  s.dlp_splits+=r.tail_splits;if(monitor&&monitor->observe(merged_positions,rels.size()))limit=true;
  return 0;
 };
 auto finish_pipeline=[&](Z g)->Z{
  while(!waiting.empty()){
   Z d=drain_one(proper(g,original)||limit);
   if(proper(d,original))g=d;
  }
  return proper(g,original)?g:finish_deferred();
 };
#endif
 while(done<maxpos){
#ifdef CAFA_CORE_III
 c3::Timer poly_timer(c3::totals,c3::polynomial);
#endif
 std::vector<unsigned> ids;Z A;bool found=false;
#ifdef CAFA_CORE_III_MATH
 if(math_size&&c3::family_trials>1){
  double best=INFINITY;unsigned options=0;std::set<std::vector<unsigned>> sampled;
  for(int retry=0;retry<3000&&options<c3::family_trials;++retry){
   std::vector<unsigned> cand;while(cand.size()<unsigned(k)){unsigned j=pool[rng()%pool.size()];if(std::find(cand.begin(),cand.end(),j)==cand.end())cand.push_back(j);}
   std::sort(cand.begin(),cand.end());if(used.count(cand)||!sampled.insert(cand).second)continue;
   Z a=1;for(unsigned j:cand)a*=fb[j].p;double ad=a.get_d();if(ad<target*.55||ad>target*1.8)continue;
   ++options;double value=c3::family_score(ad*M/sq.get_d());if(value<best){best=value;ids=std::move(cand);A=std::move(a);found=true;}
  }
  if(found){used.insert(ids);++c3::families;c3::family_options+=options;c3::family_score_sum+=best;}
 }else
#endif
 {for(int retry=0;retry<3000;++retry){ids.clear();while(ids.size()<unsigned(k)){unsigned j=pool[rng()%pool.size()];if(std::find(ids.begin(),ids.end(),j)==ids.end())ids.push_back(j);}std::sort(ids.begin(),ids.end());A=1;for(auto j:ids)A*=fb[j].p;if(A.get_d()<target*.55||A.get_d()>target*1.8||!used.insert(ids).second)continue;found=true;break;}
#ifdef CAFA_CORE_III_MATH
 if(found){++c3::families;++c3::family_options;c3::family_score_sum+=c3::family_score(A.get_d()*M/sq.get_d());}
#endif
 }
 if(!found){
#ifdef CAFA_CORE_III
 poly_timer.stop();
#endif
 #ifdef CAFA_CORE_III_FAST
 if(pipelined)return finish_pipeline(0);
#endif
 Z g=flush();return proper(g,original)?g:finish_deferred();}
 std::vector<Z> terms;Z B=0;for(auto j:ids){unsigned p=fb[j].p;Z a=A/p;unsigned gamma=uint64_t(fb[j].r1)*spow(smod(a,p),p-2,p)%p;terms.push_back(a*gamma);B+=terms.back();}
 std::vector<unsigned> inv(F),r1(F),r2(F);std::vector<std::vector<unsigned>> shift(k,std::vector<unsigned>(F));for(unsigned j=0;j<F;++j){unsigned p=fb[j].p,am=smod(A,p);if(!am)continue;
#ifdef CAFA_CORE_II
 inv[j]=c2_inverse(am,p);
#else
 inv[j]=spow(am,p-2,p);
#endif
 unsigned bm=smod(B,p);r1[j]=uint64_t((fb[j].r1+p-bm)%p)*inv[j]%p;r2[j]=uint64_t((fb[j].r2+p-bm)%p)*inv[j]%p;for(int t=0;t<k;++t)shift[t][j]=uint64_t(2*smod(terms[t],p))*inv[j]%p;}
  #ifdef CAFA_CORE_III
 poly_timer.stop();
#endif
 unsigned prev=0;for(unsigned family=0;family<(1u<<(k-1))&&done<maxpos;++family){
#ifdef CAFA_CORE_III
 c3::Timer family_timer(c3::totals,c3::polynomial);
#endif
 unsigned gray=family^(family>>1);if(family){unsigned bit=__builtin_ctz(gray^prev);bool minus=gray&(1u<<bit);if(minus)B-=2*terms[bit];else B+=2*terms[bit];
#ifdef CAFA_CORE_III_FAST
 if(c3::fast_roots)c3::update_roots(r1.data(),r2.data(),shift[bit].data(),prime_values.data(),F,minus);else
#endif
 for(unsigned j=0;j<F;++j)if(inv[j]){unsigned p=fb[j].p,d=shift[bit][j];if(accum){if(!minus&&d)d=p-d;unsigned a=r1[j]+d,b=r2[j]+d;r1[j]=a>=p?a-p:a;r2[j]=b>=p?b-p:b;}else{if(!minus)d=(p-d)%p;r1[j]=(r1[j]+d)%p;r2[j]=(r2[j]+d)%p;}}}prev=gray;
 if(flags&2){Z t;mpz_fdiv_q(t.get_mpz_t(),B.get_mpz_t(),A.get_mpz_t());B-=t*A;for(unsigned j=0;j<F;++j)if(inv[j]){unsigned p=fb[j].p,d=smod(t,p);r1[j]=(r1[j]+d)%p;r2[j]=(r2[j]+d)%p;}}
 Z numerator=B*B-n;if(numerator%A!=0)throw std::runtime_error("SIQS CRT error");Z C=numerator/A;for(unsigned j:ids){unsigned p=fb[j].p;unsigned b2=(2*smod(B,p))%p;r1[j]=r2[j]=uint64_t((p-smod(C,p))%p)*spow(b2,p-2,p)%p;}
  jobs.push_back({A,B,C,ids,r1,r2,block,done/block});done+=block;
#ifdef CAFA_CORE_III
 family_timer.stop();
#endif
 #ifdef CAFA_CORE_III_FAST
 if(pipelined){
  Job job=std::move(jobs.back());jobs.pop_back();
  waiting.push_back({collector->submit([&,job=std::move(job)]()mutable->Packet{return {collect(job),false};}),block});
  s.positions+=block;++c3::queued_jobs;
  if(waiting.size()>=workers*c3::batch_multiplier){Z g=drain_one(false);if(proper(g,original)||limit)return finish_pipeline(g);}
  continue;
 }
#endif
 if(jobs.size()>=workers
#ifdef CAFA_CORE_III_NEXT
 *c3::batch_multiplier
#endif
 ){Z g=flush();if(proper(g,original))return g;if(limit)return finish_deferred();}
 }
  }
#ifdef CAFA_CORE_III_FAST
 if(pipelined)return finish_pipeline(0);
#endif
 Z g=flush();return proper(g,original)?g:finish_deferred();
}
