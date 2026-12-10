#include <array>
#include <cstdint>
#include <iostream>
#include <vector>
extern "C" uint32_t blanczos(const uint32_t*,uint64_t,uint32_t,uint32_t,uint64_t*);
int main(){
 std::array<uint64_t,3> h{};
 if(!std::cin.read(reinterpret_cast<char*>(h.data()),sizeof(h)))return 1;
 if(!h[0]||h[0]>1000000||h[1]<h[0]+64||h[1]>1000000||h[2]%2||h[2]>100000000)return 2;
 std::vector<uint32_t> coords(h[2]);std::vector<uint64_t> result(h[1]);
 if(!std::cin.read(reinterpret_cast<char*>(coords.data()),coords.size()*sizeof(uint32_t)))return 3;
 for(size_t i=0;i<coords.size();i+=2)if(coords[i]>=h[0]||coords[i+1]>=h[1])return 4;
 auto* old=std::cout.rdbuf(std::cerr.rdbuf());
 uint32_t count=blanczos(coords.data(),coords.size()/2,uint32_t(h[0]),uint32_t(h[1]),result.data());
 std::cout.rdbuf(old);if(count>64)return 5;
 std::cout.write(reinterpret_cast<char*>(&count),sizeof(count));
 std::cout.write(reinterpret_cast<char*>(result.data()),result.size()*sizeof(uint64_t));
 return std::cout?0:6;
}
