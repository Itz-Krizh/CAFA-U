// Compare the exact coordinates of the new ladder against the original
// implementation, including consecutive calls that reuse the workspace.
#define TRAIN_BUILD
#define CAFA_CORE_IV 1
#include "universal.cpp"
#include <stdexcept>

static void require(bool ok,const char* msg){if(!ok)throw std::runtime_error(msg);}
int main(){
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
