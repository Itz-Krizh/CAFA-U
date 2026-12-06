#pragma once
#include <algorithm>
#include <cstdint>
#include <deque>
#include <iterator>
#include <stdexcept>
#include <vector>
namespace c3 {
// Input columns must contain sorted unique row indices. A singleton row
// forces its column to zero; a degree-two row forces two columns to share
// their selection bit. Replace that pair by XOR and preserve provenance.
struct Contracted {std::vector<uint32_t> coords;std::vector<std::vector<unsigned>> groups;unsigned rows=0;};
inline Contracted contract(unsigned rows,const std::vector<std::vector<unsigned>>& input,bool degree_two){
 std::vector<std::vector<unsigned>> cols=input,groups(input.size());
 std::vector<std::vector<unsigned>> adj(rows);std::vector<unsigned> degree(rows);
 std::vector<unsigned char> live(cols.size(),1);
 for(unsigned j=0;j<cols.size();++j){groups[j].push_back(j);for(auto r:cols[j]){adj[r].push_back(j);++degree[r];}}
 std::deque<unsigned> pending;for(unsigned r=0;r<rows;++r)if(degree[r]&&degree[r]<=2)pending.push_back(r);
 auto remove=[&](unsigned j){live[j]=0;for(auto r:cols[j]){--degree[r];if(degree[r]&&degree[r]<=2)pending.push_back(r);}};
 while(!pending.empty()){
  unsigned r=pending.front();pending.pop_front();if(!degree[r]||degree[r]>2||(!degree_two&&degree[r]==2))continue;
  unsigned a=UINT32_MAX,b=UINT32_MAX;
  for(auto j:adj[r])if(live[j]){if(a==UINT32_MAX)a=j;else{b=j;break;}}
  if(a==UINT32_MAX)throw std::logic_error("filter adjacency mismatch");
  if(degree[r]==1){remove(a);continue;}
  if(b==UINT32_MAX)throw std::logic_error("filter pair mismatch");
  if(cols[a].size()+cols[b].size()>96||groups[a].size()+groups[b].size()>128)continue;
  std::vector<unsigned> merged;std::set_symmetric_difference(cols[a].begin(),cols[a].end(),cols[b].begin(),cols[b].end(),std::back_inserter(merged));
  remove(a);remove(b);groups[a].insert(groups[a].end(),groups[b].begin(),groups[b].end());groups[b].clear();
  unsigned j=cols.size();cols.push_back(std::move(merged));auto provenance=std::move(groups[a]);groups.push_back(std::move(provenance));live.push_back(1);
  for(auto x:cols[j]){adj[x].push_back(j);++degree[x];if(degree[x]<=2)pending.push_back(x);}
 }
 Contracted out;std::vector<unsigned> remap(rows);
 for(unsigned r=0;r<rows;++r)if(degree[r])remap[r]=out.rows++;
 for(unsigned j=0;j<cols.size();++j)if(live[j]){
  unsigned k=out.groups.size();out.groups.push_back(std::move(groups[j]));
  for(auto r:cols[j]){out.coords.push_back(remap[r]);out.coords.push_back(k);}
 }
 return out;
}
}
