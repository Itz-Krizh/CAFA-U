#include "c3_fast.hpp"
#include "c3_pipeline.hpp"
#include "c3_filter.hpp"
#include <cassert>
#include <random>
int main(){
 std::mt19937 rng(42);std::vector<unsigned>a(1031),b(a),p(a),d(a);
 for(unsigned i=0;i<a.size();++i){p[i]=2+rng()%3000000;a[i]=rng()%p[i];b[i]=rng()%p[i];d[i]=rng()%p[i];}
 for(bool minus:{false,true}){auto x=a,y=b;c3::update_roots(x.data(),y.data(),d.data(),p.data(),a.size(),minus);
  for(unsigned i=0;i<a.size();++i){assert(x[i]==(a[i]+(minus?d[i]:p[i]-d[i]))%p[i]);assert(y[i]==(b[i]+(minus?d[i]:p[i]-d[i]))%p[i]);}}
 // Exhaustive nullspace preservation on small random matrices.
 for(unsigned trial=0;trial<300;++trial){
  unsigned rows=1+rng()%7,cols=1+rng()%9;std::vector<std::vector<unsigned>> input(cols);
  for(auto& col:input)for(unsigned r=0;r<rows;++r)if(rng()%3==0)col.push_back(r);
  auto f=c3::contract(rows,input,true);
  std::vector<unsigned> a(cols),b(f.groups.size()),map(f.groups.size());
  for(unsigned j=0;j<cols;++j)for(unsigned r:input[j])a[j]^=1u<<r;
  for(unsigned j=0;j<f.groups.size();++j)for(unsigned k:f.groups[j])map[j]^=1u<<k;
  for(unsigned i=0;i<f.coords.size();i+=2)b[f.coords[i+1]]^=1u<<f.coords[i];
  std::vector<unsigned> original,filtered;
  for(unsigned mask=0;mask<(1u<<cols);++mask){unsigned x=0;for(unsigned j=0;j<cols;++j)if(mask>>j&1)x^=a[j];if(!x)original.push_back(mask);}
  for(unsigned mask=0;mask<(1u<<b.size());++mask){unsigned x=0,y=0;for(unsigned j=0;j<b.size();++j)if(mask>>j&1){x^=b[j];y^=map[j];}if(!x)filtered.push_back(y);}
  std::sort(filtered.begin(),filtered.end());assert(original==filtered);
 }
 c3::Pool<unsigned> pool(3);std::vector<std::future<unsigned>> f;for(unsigned i=0;i<1000;++i)f.push_back(pool.submit([i]{return i*i;}));
 for(unsigned i=0;i<f.size();++i)assert(f[i].get()==i*i);
}
