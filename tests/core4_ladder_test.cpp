// Compare the exact coordinates of the new ladder against the original
// implementation, including consecutive calls that reuse the workspace.
#define TRAIN_BUILD
#define CAFA_CORE_IV 1
#include "universal.cpp"
#include <stdexcept>
#include "c4_simd.hpp"
#include "c4_cache.hpp"
#include <random>

static void require(bool ok,const char* msg){if(!ok)throw std::runtime_error(msg);}
template<bool Plain> static void test_marking(c4::SieveKernel kernel){
 std::mt19937 rng(4212026);
 for(unsigned p:{2u,3u,5u,7u,11u,13u,17u,19u,23u,29u,31u})
  for(unsigned len:{0u,1u,15u,16u,17u,31u,32u,33u,127u,511u,512u,513u,4097u,131072u}){
   for(unsigned trial=0;trial<4;++trial){
    unsigned a=rng()%p,b=trial%2?a:rng()%p;
    uint16_t w=uint16_t(rng());
    std::vector<uint16_t> ref(len+4),actual;
    for(auto& v:ref)v=uint16_t(rng());
    actual=ref;
    // Unaligned address and guard values on either side.
    c4::scalar_mark<Plain>(ref.data()+1,len,p,a,b,w);
    c4::mark<Plain>(kernel,actual.data()+1,len,p,a,b,w);
    require(ref==actual,"SIMD marking score or bounds mismatch");
   }
  }
}
template<bool Plain> static void test_cache(){
 std::mt19937 rng(4212027);
 for(unsigned len:{1u,127u,4095u,4096u,4097u,16384u,16385u,131072u}){
  for(unsigned inner:{1024u,4096u,8192u})for(unsigned outer:{4096u,16384u,32768u}){
   std::vector<uint16_t> ref(len+2),actual;
   for(auto& x:ref)x=uint16_t(rng());
   actual=ref;
   std::vector<c4::DirectMark> marks;
   unsigned split=0;
   for(unsigned p:{2u,3u,7u,11u,19u,31u,257u,1021u,4093u,8191u,16381u}){
    unsigned a=rng()%p,b=rng()%p;
    uint16_t w=uint16_t(rng());
    if(p%3==1)b=a;
    marks.push_back({p,a,b,w,a!=b});
    if(p<=1024)++split;
    c4::scalar_mark<Plain>(ref.data()+1,len,p,a,b,w);
   }
   for(unsigned lo=0;lo<len;lo+=outer)
    c4::mark_cache_block<Plain>(actual.data()+1,lo,std::min(len,lo+outer),inner,marks,split);
   require(ref==actual,"cache marking mismatch");
  }
 }
 for(unsigned block:{1024u,4096u,16384u,65536u}){
  c4::PackedHits layout(block,60000);
  require(layout.enabled(),"packed layout should fit");
  for(unsigned j:{0u,1u,59999u})for(unsigned i:{0u,1u,block-1,block,2*block+3}){
   auto h=layout.encode(i,j);
   require(layout.index(h)==j&&layout.offset(h)==i%block,"packed hit round trip");
  }
 }
 require(!c4::PackedHits(65536,65537).enabled(),"large factor-base index must use wide buckets");
}
int main(){
 test_cache<false>();test_cache<true>();
 std::cout<<"Core IV cache marking and packed bucket checks passed\\n";

 if(c4::have_avx2()){test_marking<false>(c4::SieveKernel::avx2);test_marking<true>(c4::SieveKernel::avx2);}
 if(c4::have_avx512()){test_marking<false>(c4::SieveKernel::avx512);test_marking<true>(c4::SieveKernel::avx512);}
 std::cout<<"Core IV SIMD marking equality: AVX2="<<c4::have_avx2()<<", AVX512BW="<<c4::have_avx512()<<"\\n";

 c4::BaseSample baseline{1500000,57163,500000000,500,3000000};
 c4::BaseSample trials[]={{1125000,44000,500000000,600,2500000},
                           {750000,31000,500000000,30,100000}};
 require(c4::choose_base(baseline,trials,2)==1125000,"select informative lower-cost bound");
 require(c4::choose_base(trials[1],trials,2)==750000,"uninformative baseline must retain bound");
 c4::BaseSample almost=baseline;almost.bound=1125000;almost.elapsed_us=2900000;
 require(c4::choose_base(baseline,&almost,1)==1500000,"require meaningful improvement");
 require(c4::pilot_budget(100000000000ULL,500000000)==500000000,"cap pilot work");
 require(c4::pilot_budget(3000000000ULL,500000000)==100000000,"respect shared budget fraction");
 c4::WavePolicy plan;
 require(plan.next(16,4,0)==0,"zero time must not launch");
 require(plan.next(16,4,1000)==4,"pilot must be one wave");
 require(plan.next(2,4,1000)==2,"pilot must respect remaining curves");
 plan.observe(4,4,100);
 require(plan.next(16,4,99)==0,"insufficient time for estimated wave");
 require(plan.next(16,4,250)==8,"allocate measured waves");
 require(plan.next(64,4,100000)==16,"cap speculative batch");
 plan.observe(8,4,100);
 require(plan.wave_us==100,"do not reduce estimate optimistically");
 plan.observe(8,4,400);
 require(plan.wave_us==200,"update estimate on slower work");
 require(plan.next(5,4,400)==5,"respect remaining curves");
 gmp_randclass rng(gmp_randinit_mt);rng.seed(4212026);
 for(unsigned bits:{65u,257u,320u,512u,1024u}){
  Z n=rng.get_z_bits(bits);mpz_setbit(n.get_mpz_t(),bits-1);mpz_setbit(n.get_mpz_t(),0);
  for(unsigned sample=0;sample<16;++sample){
   Z a24=rng.get_z_range(n);
   ECPoint ref{rng.get_z_range(n),rng.get_z_range(n)},fast=ref;
   c4::LadderWorkspace work;
   for(unsigned long k:{1ul,2ul,3ul,4ul,17ul,64ul,97ul,1024ul,9973ul,249989ul}){
    auto before=ec_ops;ref=emul(ref,k,a24,n);auto ref_ops=ec_ops-before;
    before=ec_ops;work.scalar(fast,k,a24,n);
    require(ec_ops-before==ref_ops,"operation count mismatch");
    require(fast.x==ref.x&&fast.z==ref.z,"exact point mismatch");
   }
  }
 }
 std::cout<<"Core IV reusable ladder coordinate checks passed\n";
}
