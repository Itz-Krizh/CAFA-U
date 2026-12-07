// Compare the exact coordinates of the new ladder against the original
// implementation, including consecutive calls that reuse the workspace.
#define TRAIN_BUILD
#define CAFA_CORE_IV 1
#include "universal.cpp"
#include <stdexcept>

static void require(bool ok,const char* msg){if(!ok)throw std::runtime_error(msg);}
int main(){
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
