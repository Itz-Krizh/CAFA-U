#pragma once
#include <array>
#include <chrono>
#include <cstdint>
#include <ostream>

namespace c3 {
// Precondition: 2 <= p, reciprocal == floor(2^32 / p).
// For every uint32_t x, the estimated quotient is exact or one too small.
inline uint32_t reciprocal(uint32_t p) { return uint32_t((uint64_t(1)<<32)/p); }
inline uint32_t remainder(uint32_t x,uint32_t p,uint32_t inv) {
    uint32_t q=uint32_t((uint64_t(x)*inv)>>32);
    uint32_t r=x-q*p;
    return r>=p?r-p:r;
}
enum Phase {setup,polynomial,sieve,screen,divide,classify,collect_wall,merge,count};
using Times=std::array<uint64_t,count>;
inline bool profile=false;
inline Times totals{};
inline uint64_t jobs=0,replayed=0;
inline void reset(){totals={};jobs=replayed=0;}
struct Timer {
    using Clock=std::chrono::steady_clock;
    Times& times;
    Phase phase;
    Clock::time_point start{};
    bool active;
    Timer(Times& t,Phase p):times(t),phase(p),active(profile){
        if(active)start=Clock::now();
    }
    void stop(){
        if(active){times[phase]+=std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-start).count();active=false;}
    }
    ~Timer(){stop();}
    Timer(const Timer&)=delete;
    Timer& operator=(const Timer&)=delete;
};
inline void add(const Times& t){if(profile)for(unsigned i=0;i<count;++i)totals[i]+=t[i];}
inline void write(std::ostream& out){
    const char* names[]={"setup_ns","polynomial_ns","sieve_worker_ns","screen_worker_ns","divide_worker_ns","classify_worker_ns","collect_wall_ns","merge_wall_ns"};
    out<<",\"siqs_profile\":{";
    for(unsigned i=0;i<count;++i){if(i)out<<',';out<<'"'<<names[i]<<"\":"<<totals[i];}
    out<<",\"jobs\":"<<jobs<<",\"replayed_jobs\":"<<replayed<<'}';
}
}
