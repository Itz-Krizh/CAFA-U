#include <pari/pari.h>
#include <algorithm>
#include <chrono>
#include <iostream>
#include <vector>
int main(){
    using U=unsigned long;
    static_assert(sizeof(U)==8,"64-bit unsigned long required");
    std::ios::sync_with_stdio(false);std::cin.tie(nullptr);
    std::vector<U> ns; U n; while(std::cin>>n) ns.push_back(n);
    pari_init(64000000,500000);
    std::vector<std::vector<U>> fs(ns.size());
    auto t=std::chrono::steady_clock::now();
    for(size_t i=0;i<ns.size();++i){
        pari_sp av=avma;GEN f=factorint(utoi(ns[i]),0);GEN p=gel(f,1),e=gel(f,2);
        for(long j=1;j<lg(p);++j){U prime=itou(gel(p,j));for(long k=0;k<itos(gel(e,j));++k)fs[i].push_back(prime);}
        std::sort(fs[i].begin(),fs[i].end());avma=av;
    }
    auto e=std::chrono::steady_clock::now();
    std::cerr<<std::chrono::duration<double,std::milli>(e-t).count()<<'\n';
    for(size_t i=0;i<ns.size();++i){std::cout<<ns[i]<<':';for(U p:fs[i])std::cout<<' '<<p;std::cout<<'\n';}
    pari_close();
}
