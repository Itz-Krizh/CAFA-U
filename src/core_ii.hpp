#pragma once
// C2 experimental structured-input front end, bounded and exact.
// Same inputs need no special-case constants. GMP verifies square candidates.
static Z c2_fermat(const Z& n) {
 Z a,v,b; mpz_sqrt(a.get_mpz_t(),n.get_mpz_t()); ++a; v=a*a-n;
 // Only square residues modulo 64 are worth a full perfect-square test.
 constexpr uint64_t mask=[](){uint64_t m=0;for(unsigned i=0;i<64;++i)m|=uint64_t(1)<<((i*i)&63);return m;}();
 for(unsigned i=0;i<8192;++i){
   if(((mask>>(v.get_ui()&63))&1)&&mpz_perfect_square_p(v.get_mpz_t())){
     mpz_sqrt(b.get_mpz_t(),v.get_mpz_t());Z d=a-b;if(proper(d,n))return d;
   }
   v+=2*a+1;++a;
 }
 return 0;
}
