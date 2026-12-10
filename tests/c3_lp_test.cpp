#include "c3_large_prime.hpp"
#include <cassert>
#include <random>
#include <numeric>
#include <map>
struct Rel {uint64_t mask=0;std::map<uint64_t,unsigned> squares;};
int main(){
 auto cancel=[](Rel& r,uint64_t p){++r.squares[p];};
 auto combine=[](Rel& a,const Rel& b){a.mask^=b.mask;for(auto [p,e]:b.squares)a.squares[p]+=e;return true;};
 // Deterministic triple/double/single relation dependency.
 c3::LPBasis<Rel> b;Rel a{1},c{2},d{4};
 assert(b.reduce({11,13,17},a,cancel,combine)==c3::LPStatus::stored);
 assert(b.reduce({11,13},c,cancel,combine)==c3::LPStatus::stored);
 assert(b.reduce({17},d,cancel,combine)==c3::LPStatus::dependency);
 assert(d.mask==7);assert(d.squares[11]==1&&d.squares[13]==1&&d.squares[17]==1);
 // Repeated primes cancel without an elimination.
 Rel sq{8};assert(b.reduce({19,19},sq,cancel,combine)==c3::LPStatus::dependency);assert(sq.squares[19]==1);
 // Compare nullity with an independent dense binary elimination on
 // random small partial-relation systems.
 std::mt19937 rng(42);
 for(unsigned trial=0;trial<300;++trial){
  c3::LPBasis<uint64_t> basis;unsigned rank=0,deps=0;unsigned piv[12]={};
  std::vector<unsigned> input;
  for(unsigned j=0;j<40;++j){
   unsigned v=0;std::vector<uint64_t> primes;
   for(unsigned k=0;k<1+rng()%3;++k){unsigned p=rng()%12;v^=1u<<p;primes.push_back(2+p);}
   input.push_back(v);unsigned x=v;
   while(x){unsigned i=31-__builtin_clz(x);if(!piv[i]){piv[i]=x;++rank;break;}x^=piv[i];}
   uint64_t mask=uint64_t(1)<<j;
   auto status=basis.reduce(primes,mask,[](uint64_t&,uint64_t){},[](uint64_t&a,uint64_t b){a^=b;return true;});
   assert(status!=c3::LPStatus::dropped);
   if(status==c3::LPStatus::dependency){++deps;unsigned sum=0;for(unsigned k=0;k<=j;++k)if(mask>>k&1)sum^=input[k];assert(mask&&sum==0);}
  }
  assert(deps==40-rank);
 }
 // Verify the multiplicative invariant independently, including reuse of
 // prior rows and cancellation of more than one prime in an elimination.
 struct Product {uint64_t raw=1,extra=1;};
 constexpr uint64_t modulus=1000003;
 for(unsigned trial=0;trial<100;++trial){
  c3::LPBasis<Product> basis;
  for(unsigned j=0;j<80;++j){
   Product rel;std::vector<uint64_t> ps;
   for(unsigned k=0;k<3;++k){uint64_t p=2+rng()%13;ps.push_back(p);rel.raw=rel.raw*p%modulus;}
   auto status=basis.reduce(ps,rel,[](Product& r,uint64_t p){r.extra=r.extra*p%modulus;},
    [](Product& a,const Product& b){a.raw=a.raw*b.raw%modulus;a.extra=a.extra*b.extra%modulus;return true;});
   if(status==c3::LPStatus::dependency)assert(rel.raw==rel.extra*rel.extra%modulus);
  }
 }
 auto split=[](uint64_t n)->uint64_t{for(uint64_t p=2;p*p<=n;++p)if(n%p==0)return p;return 0;};
 auto prime=[&](uint64_t n){return n>1&&!split(n);};
 auto t=c3::triple_split(11*13*17,10,20,split,prime);assert((t==std::array<uint64_t,3>{11,13,17}));
 assert(c3::triple_split(11*13,10,20,split,prime)[0]==0);
 assert(c3::triple_split(11*13*23,10,20,split,prime)[0]==0);
}
