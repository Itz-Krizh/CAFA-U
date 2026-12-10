#define main archived_v10_main
#include "core_v10.cpp"
#undef main
#include <gmpxx.h>
#include <limits>
using Z=mpz_class;
static_assert(sizeof(unsigned long)==8,"Linux LP64 build required");
struct Stats {uint64_t steps=0, minors=0, hits=0, native=0, fermat=0, pm1=0, curves=0, ecm=0, ecm_pairs=0, stage2_hits=0, ecm_chunk_hits=0;};
struct Piece {Z n; int status;}; // 2 proven, 1 probable, 0 unresolved composite
Z gcdz(const Z&a,const Z&b){Z g;mpz_gcd(g.get_mpz_t(),a.get_mpz_t(),b.get_mpz_t());return g;}
bool proper(const Z&g,const Z&n){return g>1&&g<n;}
unsigned long width(const Z&n){return mpz_sizeinbase(n.get_mpz_t(),2);}
std::vector<Z> chunk(const Z&x,unsigned long t,int k){std::vector<Z> a(k); Z v=x;for(int i=k-1;i>0;--i){mpz_fdiv_r_2exp(a[i].get_mpz_t(),v.get_mpz_t(),t);v>>=t;}a[0]=v;return a;}
// Preserve V10's two- and three-component determinant mechanism, using exact GMP arithmetic.
void minors(const Z&x,const Z&y,unsigned long bits,std::vector<Z>&out,Stats&s){for(int k:{2,3}){auto a=chunk(x,(bits+k-1)/k,k),b=chunk(y,(bits+k-1)/k,k);for(int i=0;i<k;++i)for(int j=i+1;j<k;++j){Z d=a[i]*b[j]-a[j]*b[i];++s.minors;if(d!=0)out.push_back(abs(d));}}}
Z fermat_big(const Z&n){Z a,b,v;mpz_sqrt(a.get_mpz_t(),n.get_mpz_t());++a;v=a*a-n;for(int i=0;i<512;++i){if(mpz_perfect_square_p(v.get_mpz_t())){mpz_sqrt(b.get_mpz_t(),v.get_mpz_t());Z d=a-b;if(proper(d,n))return d;}v+=2*a+1;++a;}return 0;}
const std::vector<unsigned>& primes_small(){static const auto ps=[](){std::vector<unsigned> r;for(unsigned i=2;i<=1000;++i){bool ok=true;for(auto p:r){if(p*p>i)break;if(i%p==0){ok=false;break;}}if(ok)r.push_back(i);}return r;}();return ps;}
Z pm1_big(const Z&n){Z a=2;for(auto p:primes_small()){unsigned long e=p;while(e<=1000/p)e*=p;mpz_powm_ui(a.get_mpz_t(),a.get_mpz_t(),e,n.get_mpz_t());}Z g=gcdz(a-1,n);return proper(g,n)?g:Z(0);}
Z rho_big(const Z&n,uint64_t budget,bool use_chunks,Stats&s){gmp_randclass rand(gmp_randinit_mt);rand.seed(n);uint64_t start=s.steps;auto bits=width(n);for(int attempt=0;attempt<12&&s.steps<budget;++attempt){Z c=rand.get_z_range(n-1)+1,y=rand.get_z_range(n-1)+1,x;uint64_t attempt_start=s.steps;auto step=[&](){y=(y*y+c)%n;++s.steps;};bool restart=false;for(uint64_t r=1; r<=budget-s.steps && r<=1048576 && !restart;r*=2){x=y;for(uint64_t j=0;j<r;++j)step();for(uint64_t k=0;k<r && s.steps<budget;k+=128){uint64_t len=std::min<uint64_t>({128,r-k,budget-s.steps});Z q=1,extra=1;std::vector<Z> diffs,ds;diffs.reserve(len);for(uint64_t j=0;j<len;++j){step();Z d=abs(x-y);q=(q*d)%n;diffs.push_back(d);if(use_chunks&&s.steps-attempt_start<=64)minors(x,y,bits,ds,s);}for(const auto&d:ds)extra=(extra*d)%n;Z g=gcdz(q,n);if(proper(g,n))return g;if(!ds.empty()){Z h=gcdz(extra,n);if(proper(h,n)){if(g==1)++s.hits;return h;}if(h==n){for(auto&d:ds){h=gcdz(d,n);if(proper(h,n)){if(g==1)++s.hits;return h;}}}}if(g==n){for(auto&d:diffs){g=gcdz(d,n);if(proper(g,n))return g;}restart=true;break;}}if(s.steps-start>=budget-start)break;}}return 0;}
#ifdef CAFA_CORE_II
#include "core_ii.hpp"
#endif
#include "ecm.hpp"
#ifdef CAFA_CORE_IV
#include "c4_ecm.hpp"
#ifdef CAFA_HAVE_GMP_ECM
#include "c4_gmp_ecm.hpp"
#endif
#ifdef CAFA_HAVE_MSIQS
#include "c4_msiqs.hpp"
#endif
#endif
#include "qs.hpp"
#include "siqs.hpp"
#include "journal.hpp"
#ifdef CAFA_TUNED
#pragma GCC push_options
#pragma GCC optimize ("O2")
#endif
#ifdef CAFA_RELEASE_CONTROLLER
#include "siqs_resume_legacy.hpp"
#endif
#include "siqs_resume.hpp"
#ifdef CAFA_TUNED
#pragma GCC pop_options
#endif
int siqs_on=0;
#ifdef CAFA_CORE_II
bool c2_auto_bound=false;
static bool controller_auto=false;
#endif
Z sieve_dispatch(const Z&n,uint64_t pos,unsigned bound,QSStats&s,bool partial){
#ifdef CAFA_CORE_II
 if(
#ifdef CAFA_RELEASE_CONTROLLER
    controller_auto &&
#endif
    siqs_on==2&&width(n)>144&&std::getenv("CAFA_COLLECT_THREADS")){
 if(c2_auto_bound&&width(n)>160&&width(n)<=196&&bound>80000&&!std::getenv("CAFA_CHECKPOINT")){
  Z g=siqs_resumable(n,std::min<uint64_t>(pos,UINT64_C(805306368)),80000,s,partial,true);if(proper(g,n))return g;
 }
 return siqs_resumable(n,pos,bound,s,partial,true);
 }
#endif
 if(siqs_on==2&&width(n)>160&&(std::getenv("CAFA_CHECKPOINT")||std::getenv("CAFA_COLLECT_THREADS"))){
#ifdef CAFA_RELEASE_CONTROLLER
  return siqs_resumable_legacy(n,pos,bound,s,partial,true);
#else
  return siqs_resumable(n,pos,bound,s,partial,true);
#endif
 }
 if(pos>2000000000ULL)pos=2000000000ULL;return siqs_on?siqs_factor(n,pos,bound,s,partial,siqs_on==2):qs_factor(n,pos,bound,s,partial);}
uint64_t qs_positions=0;unsigned qs_bound=0;bool qs_first=false,qs_partial=true;
std::array<unsigned,3> action_counts{};
#include "probability.hpp"
unsigned ecm_bound=0,ecm_curves=0,ecm_bound2=0; int ecm_mode=0, policy=0;
Z scheduled_ecm(const Z&v,Stats&s){
 if(policy>=4) return prob_search(v,s,policy);
 if(policy==0 || ecm_bound!=10000 || ecm_bound2!=100000 || ecm_curves!=16) return ecm_search(v,ecm_bound,ecm_bound2,ecm_curves,ecm_mode,s);
 Z d=ecm_search(v,1000,10000,policy==3?2:4,ecm_mode,s,16);if(proper(d,v))return d;
 if(policy!=3){d=ecm_search(v,4000,40000,4,ecm_mode,s,20);if(proper(d,v))return d;}
 return ecm_search(v,10000,100000,policy==2?12:16,ecm_mode,s);
}
#ifdef CAFA_CORE_II
#include "controller.hpp"
#endif
std::vector<Piece> universal(Z n,uint64_t budget,bool use_chunks,Stats&s){std::vector<Piece> out;std::vector<Z> todo{n};while(!todo.empty()){Z v=todo.back();todo.pop_back();if(v==1)continue;if(width(v)<=64){++s.native;for(U p:factor10<2,32,3>(v.get_ui(),1))out.push_back({Z((unsigned long)p),2});continue;}for(auto p:primes_small()){while(mpz_divisible_ui_p(v.get_mpz_t(),p)){out.push_back({Z(p),2});v/=p;}}if(v==1)continue;if(width(v)<=64){todo.push_back(v);continue;}int pr=mpz_probab_prime_p(v.get_mpz_t(),40);if(pr){out.push_back({v,pr});continue;}Z d=0;if(mpz_perfect_power_p(v.get_mpz_t())){for(unsigned long e=2;e<=width(v);++e){if(mpz_root(d.get_mpz_t(),v.get_mpz_t(),e)){break;}d=0;}}if(!proper(d,v)){
#ifdef CAFA_RELEASE_CONTROLLER
 d=controller_auto?c2_fermat(v):fermat_big(v);
#elif defined(CAFA_CORE_II)
 d=c2_fermat(v);
#else
 d=fermat_big(v);
#endif
if(proper(d,v))++s.fermat;}if(!proper(d,v)){d=pm1_big(v);if(proper(d,v))++s.pm1;}
#ifdef CAFA_CORE_II
if(controller_auto){if(!proper(d,v))d=controller_split(v,budget,use_chunks,s);if(!proper(d,v)||v%d!=0){out.push_back({v,0});continue;}todo.push_back(d);todo.push_back(v/d);continue;}
#endif
// Optional medium-size fast path: small initial rho budget and size-tiered SIQS.
if(!proper(d,v)&&std::getenv("CAFA_MEDIUM")&&siqs_on==2&&qs_positions&&width(v)>=88&&width(v)<=160){
 unsigned b=width(v);unsigned bound=b<=100?3000:b<=116?6000:b<=132?10000:b<=148?25000:60000;
 uint64_t cap=b<=100?4194304:b<=116?8388608:b<=132?16777216:b<=148?33554432:100663296;
 bool cautious=std::string(std::getenv("CAFA_MEDIUM"))=="2";
 d=rho_big(v,std::min<uint64_t>(budget,s.steps+(cautious?32768:8192)),use_chunks,s);
 if(cautious&&!proper(d,v)&&ecm_bound&&ecm_curves&&policy==0&&b>100){d=ecm_search(v,ecm_bound,ecm_bound2,std::min(ecm_curves,2u),ecm_mode,s);if(proper(d,v))++s.ecm;}
 if(cautious&&b>148){bound=120000;cap=100663296;
#if defined(CAFA_CORE_II) && !defined(CAFA_RELEASE_CONTROLLER)
 bound=22000;
#endif
}
 if(!proper(d,v))d=sieve_dispatch(v,std::min(qs_positions,cap),std::min(qs_bound,bound),qs_stats,qs_partial);
}
if(!proper(d,v))d=rho_big(v,budget,use_chunks,s);if(!proper(d,v)&&qs_first&&qs_positions&&width(v)<=(siqs_on?256:128))d=sieve_dispatch(v,qs_positions,qs_bound,qs_stats,qs_partial);if(!proper(d,v)&&ecm_bound&&ecm_curves){d=scheduled_ecm(v,s);if(proper(d,v))++s.ecm;}if(!proper(d,v)&&!qs_first&&qs_positions&&width(v)<=(siqs_on?256:128))d=sieve_dispatch(v,qs_positions,qs_bound,qs_stats,qs_partial);if(!proper(d,v)||v%d!=0){out.push_back({v,0});continue;}todo.push_back(d);todo.push_back(v/d);}std::sort(out.begin(),out.end(),[](auto&a,auto&b){return a.n<b.n;});Z product=1;for(auto&p:out)product*=p.n;if(product!=n)throw std::runtime_error("reconstruction error");return out;}
#ifndef TRAIN_BUILD
int main(int argc,char**argv){try{uint64_t budget=argc>1?std::stoull(argv[1]):1000000;bool chunks=argc<=2||std::string(argv[2])!="off";if(argc>3)ecm_bound=std::stoul(argv[3]);if(argc>4)ecm_curves=std::stoul(argv[4]);if(argc>5)ecm_bound2=std::stoul(argv[5]);if(argc>6)ecm_mode=std::stoi(argv[6]);if(argc>7)policy=std::stoi(argv[7]);if(policy<0||policy>6)throw std::invalid_argument("policy 0..6");if(policy>=4){if(argc<=8)throw std::invalid_argument("model path required");load_model(argv[8]);plans();}if(ecm_bound2>1000000||ecm_mode<0||ecm_mode>2||(ecm_bound2>ecm_bound&&ecm_bound<420))throw std::invalid_argument("stage 2 requires B1>=420 and B2<=1000000");if(ecm_bound>1000000||ecm_curves>10000)throw std::invalid_argument("ECM bounds too large");if(argc>9)qs_positions=std::stoull(argv[9]);if(argc>10)qs_bound=std::stoul(argv[10]);if(argc>11)qs_first=std::stoi(argv[11]);if(argc>12)qs_partial=std::stoi(argv[12]);if(argc>13)siqs_on=std::stoi(argv[13]);if(qs_positions&&(qs_bound<2||qs_bound>3000000||qs_positions>1000000000000ULL))throw std::invalid_argument("QS bounds");std::string text;while(std::cin>>text){Z n;if(n.set_str(text,10)!=0||n<2){std::cerr<<"invalid input: expected decimal integer >=2\n";return 2;}Stats s;qs_stats={};ec_ops=0;action_counts.fill(0);auto start=std::chrono::steady_clock::now();auto out=universal(n,budget,chunks,s);auto end=std::chrono::steady_clock::now();std::cout<<n<<"\t";for(size_t i=0;i<out.size();++i){if(i)std::cout<<" ";std::cout<<out[i].n<<":"<<out[i].status;}std::cout<<"\t"<<std::chrono::duration<double,std::micro>(end-start).count()<<"\t"<<s.steps<<"\t"<<s.minors<<"\t"<<s.hits<<"\t"<<s.native<<"\t"<<s.fermat<<"\t"<<s.pm1<<"\t"<<s.curves<<"\t"<<s.ecm<<"\t"<<s.ecm_pairs<<"\t"<<s.stage2_hits<<"\t"<<s.ecm_chunk_hits<<"\t"<<ec_ops<<"\t"<<action_counts[0]<<"\t"<<action_counts[1]<<"\t"<<action_counts[2]<<"\t"<<qs_stats.positions<<"\t"<<qs_stats.candidates<<"\t"<<qs_stats.relations<<"\t"<<qs_stats.pairs<<"\t"<<qs_stats.dependencies<<"\t"<<qs_stats.hits<<"\t"<<qs_stats.dlp_edges<<"\t"<<qs_stats.dlp_cycles<<"\t"<<qs_stats.dlp_splits<<"\n";}}catch(const std::exception&e){std::cerr<<e.what()<<"\n";return 1;}}
#endif
