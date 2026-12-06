// Educational SIQS: squarefree A, CRT sign families, Gray-code root updates,
// exact signed relations, single-large-prime pairing, dense GMP bit elimination.
#include <random>
#include <set>
static unsigned spow(unsigned a,unsigned e,unsigned p){uint64_t v=1,b=a;while(e){if(e&1)v=v*b%p;b=b*b%p;e>>=1;}return v;}
static unsigned smod(const Z&v,unsigned p){return mpz_fdiv_ui(v.get_mpz_t(),p);}
#include <climits>
#include "dlp.hpp"
// Knuth-Schroeppel-style score for odd squarefree multipliers.
static unsigned choose_multiplier(const Z& n){
 double best=-1e100; unsigned result=1;
 for(unsigned k=1;k<=47;k+=2){bool sf=true;for(unsigned p=3;p*p<=k;p+=2)if(k%(p*p)==0)sf=false;if(!sf)continue;
 unsigned m8=(smod(n,8)*k)%8; double score=-0.5*std::log(double(k))+(m8==1?2.0:m8==5?1.0:0.5)*std::log(2.0);
 for(unsigned p:primes_small()){if(p==2)continue;unsigned r=uint64_t(smod(n,p))*k%p;if(!r)score+=std::log(double(p))/p;else if(spow(r,(p-1)/2,p)==1)score+=2*std::log(double(p))/(p-1);}
 if(score>best){best=score;result=k;}}
 return result;
}
static unsigned setting(const char* name,unsigned def){const char* v=std::getenv(name);return v?unsigned(std::stoul(v)):def;}
Z siqs_factor(const Z& original,unsigned maxpos,unsigned bound,QSStats&s,bool partial,bool double_lp=false){
 const bool enhanced=width(original)>160; unsigned flags=enhanced?setting("CAFA_OPT",1):0;
 const bool sparse=enhanced && (flags&32);
 unsigned multiplier=(flags&1)?choose_multiplier(original):1; Z n=original*multiplier;

 if(n%2==0)return 2;
 Z sq;mpz_sqrt(sq.get_mpz_t(),n.get_mpz_t());if(sq*sq==n){Z g=gcdz(sq,original);return proper(g,original)?g:Z(0);}
 std::vector<bool> prime(bound+1,true);prime[0]=prime[1]=false;std::vector<QPrime> fb;
 for(unsigned p=2;p<=bound;++p)if(prime[p]){if(uint64_t(p)*p<=bound)for(unsigned j=p*p;j<=bound;j+=p)prime[j]=false;
 unsigned nm=smod(n,p),r=0;if(!nm && smod(original,p)==0)return Z(p);
 if(p==2)r=nm;else{if(!nm)r=0;else {if(spow(nm,(p-1)/2,p)!=1)continue;if(p%4==3)r=spow(nm,(p+1)/4,p);else{unsigned q=p-1,t=0;while(!(q&1)){q>>=1;++t;}unsigned z=2;while(spow(z,(p-1)/2,p)!=p-1)++z;unsigned c=spow(z,q,p),x=spow(nm,(q+1)/2,p),a=spow(nm,q,p),k=t;while(a!=1){unsigned i=0,v=a;while(v!=1){v=uint64_t(v)*v%p;++i;}unsigned b=spow(c,1u<<(k-i-1),p);x=uint64_t(x)*b%p;c=uint64_t(b)*b%p;a=uint64_t(a)*c%p;k=i;}r=x;}}}
 fb.push_back({p,r,(p-r)%p,float(std::log(double(p)))});}
 const unsigned F=fb.size();std::vector<Z> basis(F+1),comb(F+1);std::vector<QRel> rels;std::unordered_map<unsigned long,QRel> pending; LPForest forest; if(width(n)>160){forest.vertex_cap=2000000;forest.edge_cap=1500000;}
 auto submit=[&](QRel rel)->Z{++s.relations;Z v=0,dep=0;
 if(sparse){if(rel.parity!=0)mpz_setbit(v.get_mpz_t(),F);for(auto [j,e]:rel.exp)if(e&1)mpz_combit(v.get_mpz_t(),j);}else v=rel.parity;mpz_setbit(dep.get_mpz_t(),rels.size());rels.push_back(std::move(rel));while(v!=0){unsigned k=mpz_sizeinbase(v.get_mpz_t(),2)-1;if(basis[k]==0){basis[k]=v;comb[k]=dep;return 0;}v^=basis[k];dep^=comb[k];}
 ++s.dependencies;Z X=1,Y=1;std::vector<unsigned> ex(F);for(mp_bitcnt_t i=mpz_scan1(dep.get_mpz_t(),0);i<rels.size();i=mpz_scan1(dep.get_mpz_t(),i+1)){const auto&r=rels[i];X=X*r.x%n;Y=Y*r.extra%n;for(auto [k,e]:r.exp)ex[k]+=e;}for(unsigned k=0;k<F;++k){if(ex[k]&1)throw std::runtime_error("SIQS parity error");if(ex[k]){Z a=fb[k].p,b;mpz_powm_ui(b.get_mpz_t(),a.get_mpz_t(),ex[k]/2,n.get_mpz_t());Y=Y*b%n;}}
 if((X*X-Y*Y)%n!=0)throw std::runtime_error("SIQS congruence error");Z g=gcdz(X-Y,original);if(!proper(g,original))g=gcdz(X+Y,original);if(proper(g,original)){++s.hits;return g;}return 0;};
 const bool large=enhanced;const int M=large?int(setting("CAFA_M",65536)):32768; if(M<4096||M>524288)throw std::invalid_argument("M out of range");const unsigned long lpmax=partial?uint64_t(bound)*(large?setting("CAFA_SINGLE_LP",64):64):1;const U dblmax=U(bound)*(large?setting("CAFA_LP",32):8), maxco=dblmax*dblmax;float tolerance=double_lp?std::log(double(maxco))+1.0f+(flags?double(setting("CAFA_SLACK",0))/4:0):std::log(double(lpmax))+5.0f;
 double target=sq.get_d()*sqrt(2.)/M;int k=std::clamp(int(std::ceil(std::log(target)/std::log(8000.))),2,12);double ideal=pow(target,1./k);std::vector<unsigned> pool;for(unsigned i=1;i<F;++i)if(fb[i].r1!=0&&fb[i].p>=ideal*.50&&fb[i].p<=ideal*2.)pool.push_back(i);if(pool.size()<unsigned(k))return 0;
 std::mt19937_64 rng(n.get_ui()^0x97f84b23ULL);std::set<std::vector<unsigned>> used;unsigned done=0;
 while(done<maxpos){std::vector<unsigned> ids;Z A;bool found=false;for(int retry=0;retry<3000;++retry){ids.clear();while(ids.size()<unsigned(k)){unsigned j=pool[rng()%pool.size()];if(std::find(ids.begin(),ids.end(),j)==ids.end())ids.push_back(j);}std::sort(ids.begin(),ids.end());A=1;for(auto j:ids)A*=fb[j].p;if(A.get_d()<target*.55||A.get_d()>target*1.8||!used.insert(ids).second)continue;found=true;break;}if(!found)return 0;
 std::vector<Z> terms;Z B=0;for(auto j:ids){unsigned p=fb[j].p;Z a=A/p;unsigned gamma=uint64_t(fb[j].r1)*spow(smod(a,p),p-2,p)%p;terms.push_back(a*gamma);B+=terms.back();}
 std::vector<unsigned> inv(F),r1(F),r2(F);std::vector<std::vector<unsigned>> shift(k,std::vector<unsigned>(F));for(unsigned j=0;j<F;++j){unsigned p=fb[j].p,am=smod(A,p);if(!am)continue;inv[j]=spow(am,p-2,p);unsigned bm=smod(B,p);r1[j]=uint64_t((fb[j].r1+p-bm)%p)*inv[j]%p;r2[j]=uint64_t((fb[j].r2+p-bm)%p)*inv[j]%p;for(int t=0;t<k;++t)shift[t][j]=uint64_t(2*smod(terms[t],p))*inv[j]%p;}
 unsigned prev=0;for(unsigned family=0;family<(1u<<(k-1))&&done<maxpos;++family){unsigned gray=family^(family>>1);if(family){unsigned bit=__builtin_ctz(gray^prev);bool minus=gray&(1u<<bit);if(minus)B-=2*terms[bit];else B+=2*terms[bit];for(unsigned j=0;j<F;++j)if(inv[j]){unsigned p=fb[j].p,d=shift[bit][j];if(!minus)d=(p-d)%p;r1[j]=(r1[j]+d)%p;r2[j]=(r2[j]+d)%p;}}prev=gray;
 if(flags&2){Z t;mpz_fdiv_q(t.get_mpz_t(),B.get_mpz_t(),A.get_mpz_t());B-=t*A;for(unsigned j=0;j<F;++j)if(inv[j]){unsigned p=fb[j].p,d=smod(t,p);r1[j]=(r1[j]+d)%p;r2[j]=(r2[j]+d)%p;}}
 Z numerator=B*B-n;if(numerator%A!=0)throw std::runtime_error("SIQS CRT error");Z C=numerator/A;for(unsigned j:ids){unsigned p=fb[j].p;unsigned b2=(2*smod(B,p))%p;r1[j]=r2[j]=uint64_t((p-smod(C,p))%p)*spow(b2,p-2,p)%p;}
 unsigned len=std::min<unsigned>(2*M,maxpos-done);done+=len;s.positions+=len;std::vector<float> logs(len,0);std::vector<unsigned> starts1(F),starts2(F);for(unsigned j=0;j<F;++j){unsigned p=fb[j].p;starts1[j]=(r1[j]+M%p)%p;starts2[j]=(r2[j]+M%p)%p;}auto visit=[&](unsigned j,auto fun){unsigned p=fb[j].p;for(unsigned r:{starts1[j],starts2[j]}){for(unsigned i=r;i<len;i+=p)fun(i);if(r1[j]==r2[j])break;}};
 if(flags&4){ // small-prime cache tiles, disjoint tiles optionally threaded
 unsigned small=0;while(small<F&&fb[small].p<=2048)++small;
 #pragma omp parallel for schedule(static) if(setting("CAFA_THREADS",1)>1) num_threads(setting("CAFA_THREADS",1))
 for(int tile=0;tile<int(len);tile+=8192){unsigned end=std::min<unsigned>(len,tile+8192);for(unsigned j=0;j<small;++j){unsigned p=fb[j].p;for(unsigned r:{starts1[j],starts2[j]}){unsigned i=r;if(i<unsigned(tile))i+=(unsigned(tile)-i+p-1)/p*p;for(;i<end;i+=p)logs[i]+=fb[j].logp;if(r1[j]==r2[j])break;}}}
 for(unsigned j=small;j<F;++j)visit(j,[&](unsigned i){logs[i]+=fb[j].logp;});
 }else for(unsigned j=0;j<F;++j)visit(j,[&](unsigned i){logs[i]+=fb[j].logp;});
 if(flags&8){ // exact roots for powers of two; A is odd
 uint64_t a=smod(A,65536), b=smod(B,65536),c=smod(C,65536);std::vector<unsigned> roots{r1[0]};for(unsigned mod=2;mod<65536&&!roots.empty();mod*=2){std::vector<unsigned> next;unsigned m=mod*2;for(unsigned r:roots)for(unsigned rr:{r,r+mod})if(((a*rr+2*b)*rr+c)%m==0){next.push_back(rr);for(unsigned i=(rr+M)%m;i<len;i+=m)logs[i]+=fb[0].logp;}roots=std::move(next);}}

 if(large){for(unsigned j=0;j<F&&fb[j].p<=257;++j){unsigned p=fb[j].p;if(p==2)continue;unsigned am=smod(A,p),bm=smod(B,p);for(unsigned rr:{r1[j],r2[j]}){unsigned deriv=uint64_t(2)*(uint64_t(am)*rr+bm)%p;if(deriv){unsigned di=spow(deriv,p-2,p);uint64_t mod=p,r=rr;while(mod<=uint64_t(len)*4/p){Z q=(A*static_cast<unsigned long>(r)+2*B)*static_cast<unsigned long>(r)+C;Z quot=q/static_cast<unsigned long>(mod);if(q%static_cast<unsigned long>(mod)!=0)throw std::runtime_error("lift error");unsigned delta=uint64_t((p-smod(quot,p))%p)*di%p;r+=mod*delta;mod*=p;for(uint64_t i=(r+M)%mod;i<len;i+=mod)logs[i]+=fb[j].logp;}}if(r1[j]==r2[j])break;}}}
 double ad=A.get_d(),bd=B.get_d(),cd=C.get_d();std::vector<int> index(len,-1);std::vector<QRel> cand;std::vector<Z> values;
 for(unsigned i=0;i<len;++i){long x=long(i)-M;double approx=std::abs((ad*x+2*bd)*x+cd);double score=logs[i]+tolerance; if(approx>1.){int exponent=int((std::bit_cast<uint64_t>(approx)>>52)&2047)-1023; if(score+1e-5<exponent*0.6931471805599453094)continue;}if(score<std::log(std::max(1.,approx)))continue;Z q=(A*x+2*B)*x+C;if(q==0)continue;QRel r;r.x=A*x+B;r.x%=n;if(r.x<0)r.x+=n;if(q<0){mpz_setbit(r.parity.get_mpz_t(),sparse?0:F);q=-q;}for(auto j:ids){r.exp.emplace_back(j,1);if(!sparse)mpz_combit(r.parity.get_mpz_t(),j);}index[i]=cand.size();cand.push_back(std::move(r));values.push_back(q);}
 s.candidates+=cand.size();for(unsigned j=0;j<F;++j){unsigned p=fb[j].p;visit(j,[&](unsigned i){int id=index[i];if(id<0)return;auto&v=values[id];unsigned e=1;mpz_divexact_ui(v.get_mpz_t(),v.get_mpz_t(),p);while(mpz_divisible_ui_p(v.get_mpz_t(),p)){mpz_divexact_ui(v.get_mpz_t(),v.get_mpz_t(),p);++e;}if(e){cand[id].exp.emplace_back(j,e);if(!sparse&&(e&1))mpz_combit(cand[id].parity.get_mpz_t(),j);}});}
 // Classify independent residual cofactors before serial graph insertion.
 struct Cofactor {U p=0,q=0;bool split=false;};
 auto classify=[&](unsigned i){Cofactor out;const auto&v=values[i];if(v<=1||v>maxco)return out;U z=v.get_ui();bool isprime=z<=U(bound)*bound || ::prime<true>(z);if(z<=lpmax&&isprime){out.p=1;out.q=z;}else if(z>U(bound)*bound&&!isprime){out.split=true;U p=dlp_split(z);if(p>bound&&p<=dblmax&&z%p==0){U q=z/p;if(q>bound&&q<=dblmax&&::prime<true>(p)&&::prime<true>(q)){out.p=p;out.q=q;}}}return out;};
 std::vector<Cofactor> classified;if((flags&16)&&double_lp&&partial){classified.resize(cand.size());
 #pragma omp parallel for schedule(dynamic,32) if(cand.size()>=128 && setting("CAFA_THREADS",1)>1) num_threads(setting("CAFA_THREADS",1))
 for(int i=0;i<int(cand.size());++i)classified[i]=classify(i);}
 for(unsigned i=0;i<cand.size();++i){auto&r=cand[i];const auto&v=values[i];Z g;if(v==1)g=submit(std::move(r));else if(double_lp&&partial&&v>1&&v<=maxco){auto c=classified.empty()?classify(i):classified[i];if(c.split)++s.dlp_splits;if(c.p){if(c.p!=1)++s.dlp_edges;g=forest.insert(c.p,c.q,std::move(r),n,s,submit);}}else if(!double_lp&&partial&&v<=lpmax&&v>1&&mpz_probab_prime_p(v.get_mpz_t(),10)){auto lp=v.get_ui();auto it=pending.find(lp);if(it==pending.end()){if(pending.size()<250000)pending.emplace(lp,std::move(r));continue;}QRel a=std::move(it->second);pending.erase(it);r.x=r.x*a.x%n;r.extra=v;r.parity^=a.parity;r.exp.insert(r.exp.end(),a.exp.begin(),a.exp.end());++s.pairs;g=submit(std::move(r));}if(proper(g,original))return g;if(rels.size()>F+1500)return 0;}
 }
 }return 0;
}
