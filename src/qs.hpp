// Experimental single-polynomial quadratic sieve, positive x only.
#include <unordered_map>
struct QSStats {uint64_t positions=0, candidates=0, relations=0, pairs=0, dependencies=0, hits=0, dlp_edges=0, dlp_cycles=0, dlp_splits=0;};
QSStats qs_stats;
struct QPrime {unsigned p,r1,r2; float logp;};
struct QRel {Z x,parity,extra=1; std::vector<std::pair<unsigned,unsigned>> exp;};
Z qs_factor(const Z&n,unsigned maxpos,unsigned bound,QSStats&s,bool partial=true){
 if(n%2==0)return 2;
 Z m;mpz_sqrt(m.get_mpz_t(),n.get_mpz_t());if(m*m==n)return m;++m;
 std::vector<bool> prime(bound+1,true);prime[0]=prime[1]=false;std::vector<QPrime> fb;
 for(unsigned p=2;p<=bound;++p)if(prime[p]){if(uint64_t(p)*p<=bound)for(unsigned j=p*p;j<=bound;j+=p)prime[j]=false;
 unsigned nm=mpz_fdiv_ui(n.get_mpz_t(),p);if(!nm)return Z(p); unsigned r=0;
 // small factor-base primes: modular exponent and Tonelli-Shanks.
 auto powmod=[p](uint64_t a,unsigned e){uint64_t v=1;while(e){if(e&1)v=v*a%p;a=a*a%p;e>>=1;}return (unsigned)v;};
 if(p==2)r=nm;else{if(powmod(nm,(p-1)/2)!=1)continue;if(p%4==3)r=powmod(nm,(p+1)/4);else{unsigned q=p-1,t=0;while(!(q&1)){q>>=1;++t;}unsigned z=2;while(powmod(z,(p-1)/2)!=p-1)++z;unsigned c=powmod(z,q),x=powmod(nm,(q+1)/2),a=powmod(nm,q),k=t;while(a!=1){unsigned i=0,v=a;while(v!=1){v=uint64_t(v)*v%p;++i;}unsigned b=powmod(c,1u<<(k-i-1));x=uint64_t(x)*b%p;c=uint64_t(b)*b%p;a=uint64_t(a)*c%p;k=i;}r=x;}}
 unsigned mm=mpz_fdiv_ui(m.get_mpz_t(),p);fb.push_back({p,(r+p-mm)%p,(2*p-r-mm)%p,float(std::log(double(p)))});}
 const unsigned F=fb.size();std::vector<Z> basis(F),comb(F);std::vector<QRel> rels;std::unordered_map<unsigned long,QRel> pending;
 auto submit=[&](QRel rel)->Z{++s.relations;Z v=rel.parity,dep=0;mpz_setbit(dep.get_mpz_t(),rels.size());rels.push_back(std::move(rel));while(v!=0){unsigned k=mpz_sizeinbase(v.get_mpz_t(),2)-1;if(basis[k]==0){basis[k]=v;comb[k]=dep;return 0;}v^=basis[k];dep^=comb[k];}
 ++s.dependencies;Z X=1,Y=1;std::vector<unsigned> ex(F);for(mp_bitcnt_t i=mpz_scan1(dep.get_mpz_t(),0);i<rels.size();i=mpz_scan1(dep.get_mpz_t(),i+1)){const auto&r=rels[i];X=X*r.x%n;Y=Y*r.extra%n;for(auto [k,e]:r.exp)ex[k]+=e;}for(unsigned k=0;k<F;++k){if(ex[k]&1)throw std::runtime_error("QS parity error");if(ex[k]){Z a=fb[k].p,b;mpz_powm_ui(b.get_mpz_t(),a.get_mpz_t(),ex[k]/2,n.get_mpz_t());Y=Y*b%n;}}
 if((X*X-Y*Y)%n!=0)throw std::runtime_error("QS congruence error");Z g=gcdz(X-Y,n);if(!proper(g,n))g=gcdz(X+Y,n);if(proper(g,n)){++s.hits;return g;}return 0;};
 constexpr unsigned block=65536;const unsigned long lpmax=partial?uint64_t(bound)*64:1;float tolerance=std::log(double(lpmax))+5.0f;
 for(unsigned off=0;off<maxpos;off+=block){unsigned len=std::min(block,maxpos-off);s.positions+=len;std::vector<float> logs(len,0);auto visit=[&](const QPrime&p,auto fun){for(unsigned r:{p.r1,p.r2}){unsigned j=(r+p.p-off%p.p)%p.p;for(;j<len;j+=p.p)fun(j);if(p.r1==p.r2)break;}};for(const auto&p:fb)visit(p,[&](unsigned j){logs[j]+=p.logp;});
 std::vector<int> index(len,-1);std::vector<QRel> cand;std::vector<Z> values;Z first=m+off,base=first*first-n;double bd=base.get_d(),md=first.get_d();for(unsigned j=0;j<len;++j){double approx=bd+j*(2*md+j);if(logs[j]+tolerance<std::log(approx))continue;index[j]=cand.size();QRel r;r.x=first+j;cand.push_back(std::move(r));values.push_back(cand.back().x*cand.back().x-n);}
 s.candidates+=cand.size();for(unsigned k=0;k<F;++k){const auto&p=fb[k];visit(p,[&](unsigned j){int id=index[j];if(id<0)return;auto&v=values[id];unsigned e=0;while(mpz_divisible_ui_p(v.get_mpz_t(),p.p)){mpz_divexact_ui(v.get_mpz_t(),v.get_mpz_t(),p.p);++e;}if(e){cand[id].exp.emplace_back(k,e);if(e&1)mpz_setbit(cand[id].parity.get_mpz_t(),k);}});}
 for(unsigned i=0;i<cand.size();++i){auto&r=cand[i];const auto&v=values[i];Z g;if(v==1){g=submit(std::move(r));}else if(partial&&v<=lpmax&&v>1&&mpz_probab_prime_p(v.get_mpz_t(),10)){auto lp=v.get_ui();auto it=pending.find(lp);if(it==pending.end()){if(pending.size()<250000)pending.emplace(lp,std::move(r));continue;}QRel a=std::move(it->second);pending.erase(it);r.x=r.x*a.x%n;r.extra=v;r.parity^=a.parity;r.exp.insert(r.exp.end(),a.exp.begin(),a.exp.end());++s.pairs;g=submit(std::move(r));}if(proper(g,n))return g;if(rels.size()>F+1500)return 0;}
 }return 0;
}
