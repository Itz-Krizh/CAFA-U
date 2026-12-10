#include "c3_next.hpp"
#include <cassert>
#include <random>
int main(){
 std::mt19937 gen(6);
 for(unsigned k=0;k<10000;++k){float f=0;uint16_t z=0;for(unsigned j=0;j<100;++j){float w=std::log(float(2+gen()%1000000));if(f+w>400)break;f+=w;c3::accumulate(z,c3::weight<uint16_t>(w));assert(c3::score(z)>=f);}}
 uint16_t v=65000;c3::accumulate(v,uint16_t(1000));assert(v==65535);
 auto f=c3::filter(5,{{0,1},{1,2},{2},{3,4},{3,4}});
 assert(f.rows==2&&f.originals==std::vector<uint32_t>({3,4}));
 auto g=c3::filter(2,{{0},{0},{1},{1}});
 assert(g.rows==2&&g.originals.size()==4);
}
