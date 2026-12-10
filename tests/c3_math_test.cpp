#include "c3_math.hpp"
#include <cassert>
int main(){
 assert(std::abs(c3::family_score(1)-(2*std::log(2.)-2))<1e-12);
 for(double a:{0.8,1.0,1.2,1.41421356237,1.55,2.0,2.5}){
  double numeric=0;constexpr unsigned n=200000;
  for(unsigned i=0;i<n;++i){double t=(i+.5)/n;numeric+=std::log(std::abs(a*t*t-1/a));}
  assert(std::abs(numeric/n-c3::family_score(a))<0.001);
 }
 assert(c3::family_score(1.5434)<c3::family_score(1.41421356237));
 assert(c3::family_score(1.5434)<c3::family_score(2));
}
