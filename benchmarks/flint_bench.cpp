#include <flint/flint.h>
#include <flint/ulong_extras.h>
#include <algorithm>
#include <chrono>
#include <iostream>
#include <vector>
int main(){
    using U=unsigned long;
    static_assert(sizeof(U)==8,"64-bit unsigned long required");
    std::ios::sync_with_stdio(false);std::cin.tie(nullptr);
    std::vector<U> ns; U n; while(std::cin>>n) ns.push_back(n);
    std::vector<std::vector<U>> fs(ns.size());
    auto t=std::chrono::steady_clock::now();
    for(size_t i=0;i<ns.size();++i){
        n_factor_t f;n_factor_init(&f);n_factor(&f,ns[i],1);
        for(int j=0;j<f.num;++j) for(int k=0;k<f.exp[j];++k) fs[i].push_back(f.p[j]);
        std::sort(fs[i].begin(),fs[i].end());
    }
    auto e=std::chrono::steady_clock::now();
    std::cerr<<std::chrono::duration<double,std::milli>(e-t).count()<<'\n';
    for(size_t i=0;i<ns.size();++i){std::cout<<ns[i]<<':';for(U p:fs[i])std::cout<<' '<<p;std::cout<<'\n';}
    flint_cleanup();
}
