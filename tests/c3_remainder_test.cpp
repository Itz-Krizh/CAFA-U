#include "c3_profile.hpp"
#include <cassert>
#include <random>
int main(){
    std::mt19937 rng(20261206);
    for(uint32_t p=2;p<=3000000;p+=17){
        auto inv=c3::reciprocal(p);
        for(uint32_t x:{0u,1u,p-1,p,p+1,1048575u,UINT32_MAX,uint32_t(rng())})
            assert(c3::remainder(x,p,inv)==x%p);
    }
    for(unsigned i=0;i<1000000;++i){
        uint32_t p=2+uint32_t(rng())%2999999,x=rng();
        assert(c3::remainder(x,p,c3::reciprocal(p))==x%p);
    }
}
