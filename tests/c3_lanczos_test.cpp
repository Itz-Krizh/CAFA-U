#include "c3_lanczos_bridge.hpp"
#include <cassert>
#include <random>
int main(){
 constexpr unsigned rows=128,cols=256;
 std::mt19937 rng(20261206);
 std::vector<uint32_t> coords;
 for(unsigned j=0;j<cols;++j){
  std::vector<unsigned> chosen{j%rows};
  while(chosen.size()<9){unsigned r=rng()%rows;if(std::find(chosen.begin(),chosen.end(),r)==chosen.end())chosen.push_back(r);}
  std::sort(chosen.begin(),chosen.end());
  for(auto r:chosen){coords.push_back(r);coords.push_back(j);}
 }
 std::vector<uint64_t> result(cols);
 unsigned count=c3::solve_external(coords,rows,result,2);assert(count>0&&count<=64);
 for(unsigned k=0;k<count;++k){std::vector<unsigned> check(rows);bool nonzero=false;
  for(unsigned j=0;j<cols;++j)nonzero|=(result[j]>>k)&1;assert(nonzero);
  for(unsigned i=0;i<coords.size();i+=2)check[coords[i]]^=(result[coords[i+1]]>>k)&1;
  for(auto v:check)assert(!v);
 }
}
