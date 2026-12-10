#include "siqs_yield.hpp"
#include <cassert>
int main(){
 SIQSYieldMonitor slow;slow.begin(15000,4500000000ULL);
 assert(!slow.observe(500000000,0));
 assert(!slow.observe(1000000000,1000));
 assert(!slow.observe(1500000000,1500));
 assert(slow.observe(2000000000,2000));
 assert(slow.stopped&&slow.samples==3&&slow.projected>slow.cap);
 SIQSYieldMonitor advisory;advisory.allow_early_stop=false;advisory.begin(15000,4500000000ULL);
 assert(!advisory.observe(1000000000,1000));
 assert(!advisory.observe(1500000000,1500));
 assert(!advisory.observe(2000000000,2000));
 assert(!advisory.stopped&&advisory.strikes>=2&&advisory.projected>advisory.cap);
 SIQSYieldMonitor improving;improving.begin(15000,4500000000ULL);
 assert(!improving.observe(1000000000,100));
 assert(!improving.observe(1500000000,150));
 assert(!improving.observe(2000000000,6000));
 assert(!improving.observe(2500000000,10000));
 assert(!improving.observe(3000000000,15100));
 assert(!improving.stopped&&improving.strikes==0);
}
