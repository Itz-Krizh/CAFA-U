#include <algorithm>
#include <array>
#include <bit>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <numeric>
#include <string>
#include <vector>
#include <stdexcept>
using U=uint64_t; using W=__uint128_t;
constexpr U small[]={2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59,61,67,71,73,79,83,89,97};
constexpr U bases[]={2,325,9375,28178,450775,9780504,1795265022};
U root(U n){U x=(U)std::sqrt((long double)n);while(W(x+1)*(x+1)<=n)++x;while(W(x)*x>n)--x;return x;}
U add(U a,U b,U n){return a>=n-b?a-(n-b):a+b;}
U diff(U a,U b){return a>b?a-b:b-a;}
template<bool Mont, bool Split=false> struct Mod {U n,inv=0,one=1,r2=0; Mod(U v):n(v){if constexpr(Mont){inv=1;for(int i=0;i<6;i++)inv*=2-n*inv;if constexpr(!Split)inv=0-inv;one=(W(1)<<64)%n;r2=W(one)*one%n;}}
 U mul(U a,U b)const{W t=W(a)*b;if constexpr(!Mont)return t%n;else if constexpr(Split){U m=U(t)*inv;U h=U(t>>64),j=U((W(m)*n)>>64);return h>=j?h-j:h-j+n;}else{U m=U(t)*inv;W z=W(m)*n;U carry=U(t)+U(z)<U(t);W h=W(U(t>>64))+U(z>>64)+carry;return U(h>=n?h-n:h);}}
 U enc(U a)const{a%=n;if constexpr(Mont)return mul(a,r2);else return a;}
 U pow(U a,U e)const{U v=one;a=enc(a);while(e){if(e&1)v=mul(v,a);e>>=1;if(e)a=mul(a,a);}return v;}
};
template<bool M> bool prime(U n){if(n<2)return false;for(U p:small)if(n%p==0)return n==p;Mod<M> m(n);int s=std::countr_zero(n-1);U d=(n-1)>>s,minus=n-m.one;for(U a:bases){if(a%n==0)continue;U x=m.pow(a,d);if(x==m.one||x==minus)continue;bool ok=false;for(int i=1;i<s;i++){x=m.mul(x,x);if(x==minus){ok=true;break;}}if(!ok)return false;}return true;}
// Compile-time residue masks: no runtime setup. A chunk is split into 64-bit words.
template<int M> constexpr auto build_table(){std::array<U,M*M> t{};std::array<bool,M> sq{};for(int i=0;i<M;i++)sq[i*i%M]=true;for(int r=0;r<M;r++)for(int a=0;a<M;a++){U bits=0;for(int k=0;k<64;k++){int x=(a+k)%M;if(sq[(x*x+M-r)%M])bits|=U(1)<<k;}t[r*M+a]=bits;}return t;}
template<int M> inline constexpr auto table=build_table<M>();
template<int M> U get(U n,U a){return table<M>[(n%M)*M+a%M];}
U check(U n,U a){W v=W(a)*a-n;if(v>UINT64_MAX)return 0;U b=root(U(v));if(W(b)*b==v&&a-b>1)return a-b;return 0;}
// Same 512-midpoint window as V6. All variants check first midpoint directly.
U fermat(U n,U a,int mode){if(U d=check(n,a))return d;if(mode==0){for(U i=1;i<512;i++)if(U d=check(n,a+i))return d;return 0;}
 for(U i=0;i<512;i+=64){U x=a+i;U bits=get<64>(n,x);if(mode==2&&bits){bits&=get<3>(n,x);bits&=get<5>(n,x);bits&=get<7>(n,x);bits&=get<11>(n,x);bits&=get<13>(n,x);}if(i==0)bits&=~U(1);while(bits){U k=std::countr_zero(bits);if(U d=check(n,x+k))return d;bits&=bits-1;}}return 0;}
U rng(U &s){s+=0x9e3779b97f4a7c15ULL;U z=s;z=(z^(z>>30))*0xbf58476d1ce4e5b9ULL;z=(z^(z>>27))*0x94d049bb133111ebULL;return z^(z>>31);}
template<bool M, bool Split=false, int Batch=64, bool Dual=false, bool Adj=false> U rho(U n){Mod<M,Split> m(n);U seed=n;for(int attempt=0;attempt<24;attempt++){U c=m.enc(1+rng(seed)%(n-1)),y=m.enc(1+rng(seed)%(n-1));auto step=[&](U x){return add(m.mul(x,x),c,n);};U used=0;for(U r=1;used+(Adj?1:2)*r<=1048576;r*=2){U x=y;if constexpr(!Adj){for(U j=0;j<r;j++)y=step(y);used+=r;}for(U k=0;k<r;k+=Batch){U old=y,q=m.one,q2=m.one,len=std::min<U>(Batch,r-k);for(U j=0;j<len;j++){y=step(y);if constexpr(Dual){if(j&1)q2=m.mul(q2,diff(x,y));else q=m.mul(q,diff(x,y));}else q=m.mul(q,diff(x,y));}if constexpr(Dual)q=m.mul(q,q2);used+=len;U g=std::gcd(q,n);if(g>1&&g<n)return g;if(g==n){for(U j=0;j<len;j++){old=step(old);g=std::gcd(diff(x,old),n);if(g>1&&g<n)return g;}goto retry;}}}retry:;}
 // Exact fallback, potentially slow, never returns an unverified composite as prime.
 for(U p=101;p<=n/p;p+=2)if(n%p==0)return p;throw std::runtime_error("rho fallback did not find factor");}

#ifdef COUNT
U tests=0,hits=0;
#define COUNT_TEST (++tests)
#define COUNT_HIT(q,n) (hits+=(std::gcd(q,n)==1))
#else
#define COUNT_TEST ((void)0)
#define COUNT_HIT(q,n) ((void)0)
#endif
template<int Batch,int Limit> U bounded(U n){Mod<true,true> m(n);U seed=n;unsigned shift=(std::bit_width(n)+1)/2;U mask=(U(1)<<shift)-1;auto det=[&](U x,U y){return diff((x>>shift)*(y&mask),(y>>shift)*(x&mask));};for(int attempt=0;attempt<24;attempt++){U c=m.enc(1+rng(seed)%(n-1)),y=m.enc(1+rng(seed)%(n-1));auto step=[&](U x){return add(m.mul(x,x),c,n);};U used=0;for(U r=1;used+2*r<=1048576;r*=2){U x=y;{for(U j=0;j<r;j++)y=step(y);used+=r;}for(U k=0;k<r;k+=Batch){U old=y,q=m.one,len=std::min<U>(Batch,r-k);if constexpr(Limit>0){if(used+len<=Limit){U extra=m.one;for(U j=0;j<len;j++){y=step(y);q=m.mul(q,diff(x,y));U d=det(x,y);COUNT_TEST;if(d)extra=m.mul(extra,d);}U h=std::gcd(extra,n);if(h>1&&h<n){COUNT_HIT(q,n);return h;}if(h==n){U v=old;for(U j=0;j<len;j++){v=step(v);U d=det(x,v);if(d){h=std::gcd(d,n);if(h>1&&h<n){COUNT_HIT(q,n);return h;}}}}}else{for(U j=0;j<len;j++){y=step(y);q=m.mul(q,diff(x,y));}}}else{for(U j=0;j<len;j++){y=step(y);q=m.mul(q,diff(x,y));}}used+=len;U g=std::gcd(q,n);if(g>1&&g<n)return g;if(g==n){for(U j=0;j<len;j++){old=step(old);g=std::gcd(diff(x,old),n);if(g>1&&g<n)return g;}goto retry;}}}retry:;}
 // Exact fallback, potentially slow, never returns an unverified composite as prime.
 for(U p=101;p<=n/p;p+=2)if(n%p==0)return p;throw std::runtime_error("rho fallback did not find factor");}
template<int P,int L> U dispatch(U n){auto b=std::bit_width(n);if constexpr(P==0)return bounded<256,L>(n);if constexpr(P==1){if(b<=40)return bounded<32,L>(n);if(b<=48)return bounded<64,L>(n);if(b<=56)return bounded<128,L>(n);return bounded<256,L>(n);}if constexpr(P==2){if(b<=40)return bounded<32,L>(n);if(b<=48)return bounded<64,L>(n);if(b<=56)return bounded<128,L>(n);return bounded<512,L>(n);}}
template<bool M, bool Split=false, int Batch=64, bool Dual=false, bool Adj=false> std::vector<U> factor(U n,int mode){if(n<2)throw std::invalid_argument("n >= 2 required");std::vector<U> out,pending{n};while(!pending.empty()){U v=pending.back();pending.pop_back();for(U p:small)while(v%p==0){out.push_back(p);v/=p;}if(v==1)continue;if(prime<M>(v)){out.push_back(v);continue;}U s=root(v);if(W(s)*s==v){pending.push_back(s);pending.push_back(s);continue;}U d=fermat(v,s+1,mode);if(!d)d=rho<M,Split,Batch,Dual,Adj>(v);if(d<=1||d>=v||v%d)throw std::runtime_error("bad factor");pending.push_back(d);pending.push_back(v/d);}std::sort(out.begin(),out.end());return out;}

template<int P,int L> std::vector<U> factor9(U n,int mode){if(n<2)throw std::invalid_argument("n >= 2 required");std::vector<U> out,pending{n};while(!pending.empty()){U v=pending.back();pending.pop_back();for(U p:small)while(v%p==0){out.push_back(p);v/=p;}if(v==1)continue;if(prime<true>(v)){out.push_back(v);continue;}U s=root(v);if(W(s)*s==v){pending.push_back(s);pending.push_back(s);continue;}U d=fermat(v,s+1,mode);if(!d)d=dispatch<P,L>(v);if(d<=1||d>=v||v%d)throw std::runtime_error("bad factor");pending.push_back(d);pending.push_back(v/d);}std::sort(out.begin(),out.end());return out;}

#include <chrono>
template<bool Split,int Batch,bool Dual,bool Adj> void run(std::vector<U> const &ns,bool direct,int reps){std::vector<std::vector<U>> out(ns.size());std::vector<U> ds(ns.size());for(int rep=0;rep<reps;rep++){auto t=std::chrono::steady_clock::now();if(direct){for(size_t i=0;i<ns.size();i++)ds[i]=rho<true,Split,Batch,Dual,Adj>(ns[i]);}else{for(size_t i=0;i<ns.size();i++)out[i]=factor<true,Split,Batch,Dual,Adj>(ns[i],1);}auto e=std::chrono::steady_clock::now();std::cerr<<std::chrono::duration<double,std::milli>(e-t).count()<<"\n";}for(size_t i=0;i<ns.size();i++){std::cout<<ns[i]<<":";if(direct)std::cout<<" "<<ds[i];else for(U p:out[i])std::cout<<" "<<p;std::cout<<"\n";}}
template<int P,int L> void run9(std::vector<U> const &ns,bool direct,int reps){std::vector<std::vector<U>> out(ns.size());std::vector<U> ds(ns.size());for(int rep=0;rep<reps;rep++){
#ifdef COUNT
 tests=hits=0;
#endif
 auto t=std::chrono::steady_clock::now();if(direct){for(size_t i=0;i<ns.size();i++)ds[i]=dispatch<P,L>(ns[i]);}else{for(size_t i=0;i<ns.size();i++)out[i]=factor9<P,L>(ns[i],1);}auto e=std::chrono::steady_clock::now();std::cerr<<std::chrono::duration<double,std::milli>(e-t).count();
#ifdef COUNT
 std::cerr<<","<<tests<<","<<hits;
#endif
 std::cerr<<"\n";}for(size_t i=0;i<ns.size();i++){std::cout<<ns[i]<<":";if(direct)std::cout<<" "<<ds[i];else for(U p:out[i])std::cout<<" "<<p;std::cout<<"\n";}}
template<int Batch,int Limit,int Policy> U bounded10(U n){Mod<true,true> m(n);U seed=n;unsigned shift=(std::bit_width(n)+1)/2;U mask=(U(1)<<shift)-1;auto det=[&](U x,U y){return diff((x>>shift)*(y&mask),(y>>shift)*(x&mask));};unsigned bits=std::bit_width(n),t=(bits+2)/3;U mask3=(U(1)<<t)-1;
 auto minors=[&](U x,U y){U a=x>>(2*t),b=(x>>t)&mask3,c=x&mask3,d=y>>(2*t),e=(y>>t)&mask3,f=y&mask3;return std::array<U,3>{diff(a*e,b*d),diff(a*f,c*d),diff(b*f,c*e)};};
 bool three=bits<=((Policy==2||Policy==4)?40:32); bool two=(!three||Policy==3||Policy==4); if constexpr(Policy==5){three=bits<=32;two=false;} if constexpr(Policy==6){three=false;two=true;}
 for(int attempt=0;attempt<24;attempt++){U c=m.enc(1+rng(seed)%(n-1)),y=m.enc(1+rng(seed)%(n-1));auto step=[&](U x){return add(m.mul(x,x),c,n);};U used=0;for(U r=1;used+2*r<=1048576;r*=2){U x=y;{for(U j=0;j<r;j++)y=step(y);used+=r;}for(U k=0;k<r;k+=Batch){U old=y,q=m.one,len=std::min<U>(Batch,r-k);if constexpr(Limit>0){if(used+len<=Limit&&(two||three)){U extra=m.one;for(U j=0;j<len;j++){y=step(y);q=m.mul(q,diff(x,y));if(two){U d=det(x,y);COUNT_TEST;if(d>=101)extra=m.mul(extra,d);}if(three){auto ds=minors(x,y);for(U &d:ds){COUNT_TEST;if(d<101)d=1;}if(bits<=32){extra=m.mul(extra,ds[0]*ds[1]*ds[2]);}else{extra=m.mul(extra,ds[0]*ds[1]);extra=m.mul(extra,ds[2]);}}}U h=std::gcd(extra,n);if(h>1&&h<n){COUNT_HIT(q,n);return h;}if(h==n){U v=old;for(U j=0;j<len;j++){v=step(v);if(two){U d=det(x,v);if(d){h=std::gcd(d,n);if(h>1&&h<n){COUNT_HIT(q,n);return h;}}}if(three){for(U d:minors(x,v)){if(d){h=std::gcd(d,n);if(h>1&&h<n){COUNT_HIT(q,n);return h;}}}}}}}else{for(U j=0;j<len;j++){y=step(y);q=m.mul(q,diff(x,y));}}}else{for(U j=0;j<len;j++){y=step(y);q=m.mul(q,diff(x,y));}}used+=len;U g=std::gcd(q,n);if(g>1&&g<n)return g;if(g==n){for(U j=0;j<len;j++){old=step(old);g=std::gcd(diff(x,old),n);if(g>1&&g<n)return g;}goto retry;}}}retry:;}
 // Exact fallback, potentially slow, never returns an unverified composite as prime.
 for(U p=101;p<=n/p;p+=2)if(n%p==0)return p;throw std::runtime_error("rho fallback did not find factor");}
template<int P,int L,int Policy> U dispatch10(U n){auto b=std::bit_width(n);if constexpr(P==0)return bounded10<256,L,Policy>(n);if constexpr(P==1){if(b<=40)return bounded10<32,L,Policy>(n);if(b<=48)return bounded10<64,L,Policy>(n);if(b<=56)return bounded10<128,L,Policy>(n);return bounded10<256,L,Policy>(n);}if constexpr(P==2){if(b<=40)return bounded10<32,L,Policy>(n);if(b<=48)return bounded10<64,L,Policy>(n);if(b<=56)return bounded10<128,L,Policy>(n);return bounded10<512,L,Policy>(n);}}
template<int P,int L,int Policy> std::vector<U> factor10(U n,int mode){if(n<2)throw std::invalid_argument("n >= 2 required");std::vector<U> out,pending{n};while(!pending.empty()){U v=pending.back();pending.pop_back();for(U p:small)while(v%p==0){out.push_back(p);v/=p;}if(v==1)continue;if(prime<true>(v)){out.push_back(v);continue;}U s=root(v);if(W(s)*s==v){pending.push_back(s);pending.push_back(s);continue;}U d=fermat(v,s+1,mode);if(!d)d=dispatch10<P,L,Policy>(v);if(d<=1||d>=v||v%d)throw std::runtime_error("bad factor");pending.push_back(d);pending.push_back(v/d);}std::sort(out.begin(),out.end());return out;}

template<int P,int L,int Policy> void run10(std::vector<U> const &ns,bool direct,int reps){std::vector<std::vector<U>> out(ns.size());std::vector<U> ds(ns.size());for(int rep=0;rep<reps;rep++){
#ifdef COUNT
 tests=hits=0;
#endif
 auto t=std::chrono::steady_clock::now();if(direct){for(size_t i=0;i<ns.size();i++)ds[i]=dispatch10<P,L,Policy>(ns[i]);}else{for(size_t i=0;i<ns.size();i++)out[i]=factor10<P,L,Policy>(ns[i],1);}auto e=std::chrono::steady_clock::now();std::cerr<<std::chrono::duration<double,std::milli>(e-t).count();
#ifdef COUNT
 std::cerr<<","<<tests<<","<<hits;
#endif
 std::cerr<<"\n";}for(size_t i=0;i<ns.size();i++){std::cout<<ns[i]<<":";if(direct)std::cout<<" "<<ds[i];else for(U p:out[i])std::cout<<" "<<p;std::cout<<"\n";}}
int main(int argc,char**argv){std::ios::sync_with_stdio(false);std::cin.tie(nullptr);std::string mode=argc>1?argv[1]:"base";bool direct=argc>2&&std::string(argv[2])=="rho";int reps=argc>3?std::stoi(argv[3]):1;U n;std::vector<U> ns;while(std::cin>>n)ns.push_back(n);
#define RUN(name,S,B,D,A) if(mode==name){run<S,B,D,A>(ns,direct,reps);return 0;}
RUN("base",false,64,false,false) RUN("split",true,64,false,false) RUN("dual",true,64,true,false) RUN("adj",true,64,false,true) RUN("b32",true,32,false,false) RUN("b128",true,128,false,false) RUN("b256",true,256,false,false) RUN("b512",true,512,false,false) RUN("adj128",true,128,false,true) RUN("dual128",true,128,true,false)

#define B9(name,P,L) if(mode==name){run9<P,L>(ns,direct,reps);return 0;}
B9("p0c0",0,0)
B9("p0c8",0,8)
B9("p0c32",0,32)
B9("p0c128",0,128)
B9("p0c512",0,512)
B9("p1c0",1,0)
B9("p1c8",1,8)
B9("p1c32",1,32)
B9("p1c128",1,128)
B9("p1c512",1,512)
B9("p2c0",2,0)
B9("p2c8",2,8)
B9("p2c32",2,32)
B9("p2c128",2,128)
B9("p2c512",2,512)
if(mode=="v10_1_32"){run10<2,32,1>(ns,direct,reps);return 0;}
if(mode=="v10_1_128"){run10<2,128,1>(ns,direct,reps);return 0;}
if(mode=="v10_2_32"){run10<2,32,2>(ns,direct,reps);return 0;}
if(mode=="v10_2_128"){run10<2,128,2>(ns,direct,reps);return 0;}
if(mode=="v10_3_32"){run10<2,32,3>(ns,direct,reps);return 0;}
if(mode=="v10_3_128"){run10<2,128,3>(ns,direct,reps);return 0;}
if(mode=="v10_4_32"){run10<2,32,4>(ns,direct,reps);return 0;}
if(mode=="v10_4_128"){run10<2,128,4>(ns,direct,reps);return 0;}
if(mode=="v10_5_32"){run10<2,32,5>(ns,direct,reps);return 0;}
if(mode=="v10_5_128"){run10<2,128,5>(ns,direct,reps);return 0;}
if(mode=="v10_6_32"){run10<2,32,6>(ns,direct,reps);return 0;}
if(mode=="v10_6_128"){run10<2,128,6>(ns,direct,reps);return 0;}
return 2;}
