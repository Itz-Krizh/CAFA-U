#pragma once

// Hybrid sparse GF(2) elimination. Pivots are compact index lists until fill-in.
// Keep exact original relation provenance using GMP bitsets.
struct HybridGF2 {
 struct Row {std::vector<unsigned> sparse; Z dense; Z provenance; bool occupied=false;};
 std::vector<Row> pivots; bool enabled; unsigned cutoff=48;
 uint64_t sparse_pivots=0,dense_pivots=0,sparse_xors=0,dense_xors=0;
 explicit HybridGF2(unsigned n,bool on):pivots(n),enabled(on){}
 bool reduce(Z v,Z& dep) {
  std::vector<unsigned> a,tmp; bool small=enabled && mpz_popcount(v.get_mpz_t())<=cutoff;
  if(small){for(mp_bitcnt_t j=mpz_scan1(v.get_mpz_t(),0);j< pivots.size();j=mpz_scan1(v.get_mpz_t(),j+1))a.push_back(j);v=0;}
  auto expand=[&](){for(unsigned j:a)mpz_setbit(v.get_mpz_t(),j);a.clear();small=false;};
  while(small?!a.empty():v!=0){
   unsigned k=small?a.back():mpz_sizeinbase(v.get_mpz_t(),2)-1;auto& p=pivots[k];
   if(!p.occupied){p.occupied=true;p.provenance=dep;if(small){p.sparse=std::move(a);++sparse_pivots;}else{p.dense=std::move(v);++dense_pivots;}return false;}
   if(small && !p.sparse.empty()){
    tmp.clear();std::set_symmetric_difference(a.begin(),a.end(),p.sparse.begin(),p.sparse.end(),std::back_inserter(tmp));a.swap(tmp);++sparse_xors;if(a.size()>cutoff)expand();
   }else{if(small)expand();if(p.sparse.empty())v^=p.dense;else for(unsigned j:p.sparse)mpz_combit(v.get_mpz_t(),j);++dense_xors;}
   dep^=p.provenance;
  }
  return true;
 }
};
