#include <flint/flint.h>
#include <flint/fmpz.h>
#include <flint/fmpz_factor.h>
#include <algorithm>
#include <chrono>
#include <cstdlib>
#include <iostream>
#include <string>
#include <vector>
int main(int argc,char**argv){
 if(argc!=3)return 2;
 int threads=std::atoi(argv[1]);if(threads<1||threads>16)return 2;
 flint_set_num_threads(threads);
 fmpz_t n;fmpz_init(n);
 if(fmpz_set_str(n,argv[2],10)||fmpz_cmp_ui(n,2)<0){fmpz_clear(n);return 2;}
 fmpz_factor_t f;fmpz_factor_init(f);
 auto t=std::chrono::steady_clock::now();
 fmpz_factor(f,n);
 auto e=std::chrono::steady_clock::now();
 std::vector<std::string> factors;
 for(slong i=0;i<f->num;++i){
  char* p=fmpz_get_str(nullptr,10,f->p+i);
  for(ulong j=0;j<f->exp[i];++j)factors.emplace_back(p);
  flint_free(p);
 }
 std::cout<<"{\"elapsed_us\":"<<std::chrono::duration<double,std::micro>(e-t).count()<<",\"factors\":[";
 for(size_t i=0;i<factors.size();++i){if(i)std::cout<<',';std::cout<<'"'<<factors[i]<<'"';}
 std::cout<<"]}\n";
 fmpz_factor_clear(f);fmpz_clear(n);flint_cleanup();return 0;
}
