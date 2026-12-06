#include "c3_fast.hpp"
#include "c3_pipeline.hpp"
#include <cassert>
#include <random>
int main(){
 std::mt19937 rng(42);std::vector<unsigned>a(1031),b(a),p(a),d(a);
 for(unsigned i=0;i<a.size();++i){p[i]=2+rng()%3000000;a[i]=rng()%p[i];b[i]=rng()%p[i];d[i]=rng()%p[i];}
 for(bool minus:{false,true}){auto x=a,y=b;c3::update_roots(x.data(),y.data(),d.data(),p.data(),a.size(),minus);
  for(unsigned i=0;i<a.size();++i){assert(x[i]==(a[i]+(minus?d[i]:p[i]-d[i]))%p[i]);assert(y[i]==(b[i]+(minus?d[i]:p[i]-d[i]))%p[i]);}}
 c3::Pool<unsigned> pool(3);std::vector<std::future<unsigned>> f;for(unsigned i=0;i<1000;++i)f.push_back(pool.submit([i]{return i*i;}));
 for(unsigned i=0;i<f.size();++i)assert(f[i].get()==i*i);
}
