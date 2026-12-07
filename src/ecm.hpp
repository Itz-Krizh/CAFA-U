#include <atomic>
#ifdef CAFA_CORE_IV
static thread_local uint64_t ec_ops=0;
#else
static uint64_t ec_ops=0;
#endif
// Experimental stage-1 ECM, Montgomery x/z coordinates, Suyama parametrization.
// Reference: https://flintlib.org/doc/algorithms/number-theory/ecm.html
struct ECPoint { Z x,z; };
Z emod(Z a,const Z& n){a%=n;if(a<0)a+=n;return a;}
ECPoint edbl(const ECPoint&p,const Z&a24,const Z&n){
 ++ec_ops; Z u=emod(p.x+p.z,n),v=emod(p.x-p.z,n);u=emod(u*u,n);v=emod(v*v,n);Z w=emod(u-v,n);
 return {emod(u*v,n),emod(w*(v+a24*w),n)};
}
ECPoint eadd(const ECPoint&p,const ECPoint&q,const ECPoint&d,const Z&n){
 ++ec_ops; Z u=emod((p.x+p.z)*(q.x-q.z),n),v=emod((p.x-p.z)*(q.x+q.z),n);Z s=u+v,t=u-v;
 return {emod(d.z*s*s,n),emod(d.x*t*t,n)};
}
ECPoint emul(const ECPoint&p,unsigned long k,const Z&a24,const Z&n){
 if(k==1)return p; ECPoint r=p,s=edbl(p,a24,n);
 for(int b=int(std::bit_width(k))-2;b>=0;--b){auto v=eadd(r,s,p,n);if((k>>b)&1){s=edbl(s,a24,n);r=std::move(v);}else{r=edbl(r,a24,n);s=std::move(v);}}return r;
}
std::vector<unsigned long> ecm_powers(unsigned B){std::vector<bool> composite(B+1);std::vector<unsigned long> out;for(unsigned p=2;p<=B;++p){if(composite[p])continue;if(p<=B/p)for(unsigned j=p*p;j<=B;j+=p)composite[j]=true;unsigned long k=p;while(k<=B/p)k*=p;out.push_back(k);}return out;}
// Standard continuation with D=210 and symmetric prime pairing.
struct Continuation { static constexpr unsigned D=210; unsigned lo=0,hi=0; std::vector<std::vector<unsigned>> rows;
 Continuation(unsigned B1,unsigned B2){if(B2<=B1)return; std::vector<bool> composite(B2+1);for(unsigned p=2;p<=B2/p;++p)if(!composite[p])for(unsigned j=p*p;j<=B2;j+=p)composite[j]=true;lo=(B1+1+D/2)/D;hi=(B2+D/2)/D;rows.resize(hi-lo+1);for(unsigned p=B1+1;p<=B2;++p)if(!composite[p]){unsigned k=(p+D/2)/D;if(k<2)continue;unsigned j=unsigned(std::abs(long(p)-long(k*D)));if(j&&std::gcd(j,D)==1)rows[k-lo].push_back(j);}for(auto&r:rows){std::sort(r.begin(),r.end());r.erase(std::unique(r.begin(),r.end()),r.end());}}
};
Z ecm_stage2(const ECPoint&Q,const Z&a24,const Z&n,const Continuation&t,int mode,Stats&s,const std::atomic<bool>* stop=nullptr,bool* cancelled=nullptr,bool reuse=false){
 reuse=reuse&&mode==0;
 if(t.rows.empty()||t.lo<2)return 0;
 std::array<ECPoint,106> baby;std::array<Z,106> diag;
 for(unsigned j=1;j<=105;++j)if(std::gcd(j,210u)==1){baby[j]=emul(Q,j,a24,n);if(mode)diag[j]=emod(baby[j].x*baby[j].z,n);}
 auto step=emul(Q,t.D,a24,n),prev=emul(step,t.lo-1,a24,n),giant=emul(step,t.lo,a24,n);
 Z prod=1,extra=1;std::vector<Z> batch,extras;batch.reserve(128);if(reuse)batch.resize(128);unsigned used=0,checked=0;
 auto flush=[&]()->Z{Z g=gcdz(prod,n);if(proper(g,n))return g;if(g==n)for(unsigned i=0;i<(reuse?used:batch.size());++i){Z h=gcdz(batch[i],n);if(proper(h,n))return h;}if(!extras.empty()){Z h=gcdz(extra,n);if(proper(h,n)){if(g==1)++s.ecm_chunk_hits;return h;}if(h==n)for(const auto&d:extras){h=gcdz(d,n);if(proper(h,n)){if(g==1)++s.ecm_chunk_hits;return h;}}}prod=1;extra=1;if(reuse)used=0;else batch.clear();extras.clear();return 0;};
 for(unsigned k=t.lo;k<=t.hi;++k){if(stop&&stop->load(std::memory_order_relaxed)){if(cancelled)*cancelled=true;return 0;}Z gd;if(mode)gd=emod(giant.x*giant.z,n);for(unsigned j:t.rows[k-t.lo]){const auto&b=baby[j];if(reuse){
 // Reuse GMP limb storage and avoid constructing temporary mpz objects.
 Z& d=batch[used++];mpz_mul(d.get_mpz_t(),giant.x.get_mpz_t(),b.z.get_mpz_t());
 mpz_submul(d.get_mpz_t(),b.x.get_mpz_t(),giant.z.get_mpz_t());
 mpz_mod(d.get_mpz_t(),d.get_mpz_t(),n.get_mpz_t());
 mpz_mul(prod.get_mpz_t(),prod.get_mpz_t(),d.get_mpz_t());
 mpz_mod(prod.get_mpz_t(),prod.get_mpz_t(),n.get_mpz_t());
 ++s.ecm_pairs;if(used==128){Z g=flush();if(proper(g,n))return g;}continue;
 }Z d;if(mode)d=emod((giant.x-b.x)*(giant.z+b.z)-gd+diag[j],n);else d=emod(giant.x*b.z-b.x*giant.z,n);++s.ecm_pairs;prod=emod(prod*d,n);batch.push_back(d);
 // Experimental original radix minors on X coordinates only; same bounded check count per curve.
 if(mode==2&&checked<16){++checked;size_t begin=extras.size();minors(giant.x,b.x,width(n),extras,s);for(size_t i=begin;i<extras.size();++i)extra=emod(extra*extras[i],n);}
 if(batch.size()==128){Z g=flush();if(proper(g,n))return g;}}
 if(k<t.hi){auto next=eadd(giant,step,prev,n);prev=std::move(giant);giant=std::move(next);}}
 return flush();}
Z ecm_search(const Z&n,unsigned B,unsigned B2,unsigned curves,int mode,Stats&s,unsigned offset=0){auto powers=ecm_powers(B);Continuation table(B,B2);gmp_randclass rng(gmp_randinit_mt);rng.seed(n+20261204);for(unsigned j=0;j<offset;++j)rng.get_z_range(n-6);for(unsigned i=0;i<curves;++i){++s.curves;Z sigma=rng.get_z_range(n-6)+6,u=emod(sigma*sigma-5,n),v=emod(4*sigma,n),u3=emod(u*u*u,n),v3=emod(v*v*v,n);Z den=emod(16*u3*v,n),g=gcdz(den,n),inv;if(proper(g,n))return g;if(g!=1||!mpz_invert(inv.get_mpz_t(),den.get_mpz_t(),n.get_mpz_t()))continue;Z w=v-u,a24=emod(w*w*w*(3*u+v)*inv,n);Z disc=gcdz(a24*(a24-1),n);if(proper(disc,n))return disc;if(disc!=1)continue;ECPoint p{u3,v3};for(auto k:powers)p=emul(p,k,a24,n);g=gcdz(p.z,n);if(proper(g,n))return g;if(g==1&&B2>B){g=ecm_stage2(p,a24,n,table,mode,s);if(proper(g,n)){++s.stage2_hits;return g;}}}return 0;}
