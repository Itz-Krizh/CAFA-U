#include <gmpxx.h>
#include <vector>
#include <algorithm>
#include <iterator>
#include <cstdint>
#include <random>
#include <cassert>
#include <iostream>
using Z=mpz_class;
#include "sparse_matrix.hpp"
int main(){std::mt19937 rng(20261205); unsigned count=0,deps=0;for(unsigned test=0;test<100;++test){unsigned cols=64+rng()%200;HybridGF2 a(cols,false),b(cols,true);std::vector<Z> rows;for(unsigned i=0;i<cols+30;++i){Z r=0;unsigned weight=1+rng()%std::min(100u,cols);for(unsigned j=0;j<weight;++j)mpz_combit(r.get_mpz_t(),rng()%cols);rows.push_back(r);Z x=0,y=0;mpz_setbit(x.get_mpz_t(),i);y=x;bool da=a.reduce(r,x),db=b.reduce(r,y);assert(da==db&&x==y);if(da){Z check=0;for(mp_bitcnt_t j=mpz_scan1(y.get_mpz_t(),0);j<rows.size();j=mpz_scan1(y.get_mpz_t(),j+1))check^=rows[j];assert(check==0&&y!=0);++deps;}++count;}}std::cout<<"rows="<<count<<" dependencies="<<deps<<" failures=0\n";}
