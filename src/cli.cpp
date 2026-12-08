#include <charconv>
#include <cstdlib>
#define TRAIN_BUILD
#include "universal.cpp"
static uint64_t parse_num(std::string s,uint64_t low,uint64_t high){uint64_t v=0;auto r=std::from_chars(s.data(),s.data()+s.size(),v);if(r.ec!=std::errc{}||r.ptr!=s.data()+s.size()||v<low||v>high)throw std::invalid_argument("numeric option out of range: "+s);return v;}
static void setting_set(const char* key,std::string value){if(setenv(key,value.c_str(),1))throw std::runtime_error("environment setup failed");}
int main(int argc,char** argv){try{
 std::string profile=
#ifdef CAFA_CORE_II
 "auto"
#else
 "standard"
#endif
 ,checkpoint;std::vector<std::string> inputs;uint64_t rho=100000,pos=UINT64_MAX;unsigned bound=0,threads=0;bool require=false;
#ifdef CAFA_CORE_III_LP
 c3::filter_probe=false;
#endif
 for(int i=1;i<argc;++i){std::string a=argv[i];auto val=[&](){if(++i>=argc)throw std::invalid_argument("missing value for "+a);return std::string(argv[i]);};
 if(a=="--version"){std::cout<<
#if defined(CAFA_CORE_IV)
 "CAFA-U Core IV experimental 0.3 (balanced SIQS experiments)\n"
#elif defined(CAFA_CORE_III_LP)
 "CAFA-U Core III experimental 0.6 (large-prime parity basis)\n"
#elif defined(CAFA_CORE_III_MATH)
 "CAFA-U Core III experimental 0.5 (mathematical yield)\n"
#elif defined(CAFA_CORE_III_PERIODIC)
 "CAFA-U Core III experimental 0.4 (periodic sieve and native Hensel lift)\n"
#elif defined(CAFA_CORE_III_FAST)
 "CAFA-U Core III experimental 0.3 (continuous collector)\n"
#elif defined(CAFA_CORE_III_NEXT)
 "CAFA-U Core III experimental 0.2 (integer sieve and optional Block Lanczos)\n"
#elif defined(CAFA_CORE_III)
 "CAFA-U Core III experimental 0.1 (profiling and verification)\n"
#elif defined(CAFA_CORE_II)
 "CAFA-U Core II experimental 0.5 (balanced SIQS pilot)\n"
#else
 "CAFA-U 0.9.0-rc1\n"
#endif
 ;return 0;}if(a=="--help"){std::cout<<
#if defined(CAFA_CORE_IV)
 "CAFA-U Core IV experimental 0.3.3; Usage: cafa-c4 [--c4-deep] [--c4-stage1-reuse] [--c4-stage2-reuse] [--c4-curves N] [--c4-stages N] [--c4-sieve] [--c4-balanced] [--c4-smart] [--c4-adaptive] [--c4-cache-sieve] [--c4-cache-inner N] [--c4-cache-small N] [--c4-simd scalar|auto|avx2|avx512] [--c4-simd-prime N] [--c4-tune-base] [--c4-pilot-positions N] [--c4-ecm-ms N] [--c4-total-curves N] [--c4-probe 0..64] [--c4-poly-prime N] [--siqs-profile] [--profile auto|standard|balanced|extended]"
#elif defined(CAFA_CORE_III_LP)
 "CAFA-U Core III experimental 0.6; Usage: cafa-c3-lp [--triple-large-prime] [--triple-span 2..16] [--lp-width-cap N] [--filter-probe] [--siqs-profile] [--pilot-bound N] [--dlp-effort N] [--profile auto|standard|balanced|extended]"
#elif defined(CAFA_CORE_III_MATH)
 "CAFA-U Core III experimental 0.5; Usage: cafa-c3-math [--family-trials N] [--no-two-powers] [--no-filter-probe] [--strict-cofactors] [--dlp-effort N] [--pilot-bound N] [--adaptive-pilot] [--siqs-profile] [--lp-multiplier N] [--profile auto|standard|balanced|extended]"
#elif defined(CAFA_CORE_III_PERIODIC)
 "CAFA-U Core III experimental 0.4; Usage: cafa-c3-periodic [--no-wheel] [--wheel-prime 3|5|7|11] [--gmp-lift] [--full-log] [--saturating-add] [--siqs-profile] [--no-pipeline] [--score-scale 128|256] [--sieve-tighten N] [--lp-multiplier N] [--profile auto|standard|balanced|extended]"
#elif defined(CAFA_CORE_III_FAST)
 "CAFA-U Core III experimental 0.3; Usage: cafa-c3-fast [--siqs-profile] [--no-pipeline] [--no-fast-roots] [--score-scale 128|256] [--sieve-tighten N] [--sieve-slack N] [--lp-multiplier N] [--single-lp-multiplier N] [--no-early-lanczos] [--no-structured-filter] [--lanczos-threads N] [--float-sieve] [--unblocked-sieve] [--gaussian] [--batch-multiplier N] [--sieve-half N] [--bucket-size N] [--profile auto|standard|balanced|extended]"
#elif defined(CAFA_CORE_III_NEXT)
 "CAFA-U Core III experimental 0.2; Usage: cafa-c3-next [--siqs-profile] [--float-sieve] [--unblocked-sieve] [--gaussian] [--batch-multiplier N] [--sieve-half N] [--bucket-size N] [--profile auto|standard|balanced|extended]"
#elif defined(CAFA_CORE_III)
 "CAFA-U Core III experimental 0.1; default profile: auto\nUsage: cafa-c3 [--siqs-profile] [--profile auto|standard|balanced|extended]"
#elif defined(CAFA_CORE_II)
 "CAFA-U Core II experimental 0.5; default profile: auto\nUsage: cafa-c2 [--profile auto|standard|balanced|extended]"
#else
 "CAFA-U 0.9.0-rc1\nUsage: cafa [--profile standard|balanced|extended]"
#endif
 " [--threads N] [--rho-steps N] [--sieve-positions N] [--factor-base N] [--checkpoint DIR] [--require-complete] [N ...]\nNo N: read decimal integers from stdin. JSON Lines output. Input: 2 to 4096 bits (minimum integer 2).\nExit: 0 valid results; 1 engine error; 2 invalid input/options; 3 unresolved if --require-complete.\n";return 0;}
 #ifdef CAFA_CORE_III
 if(a=="--siqs-profile"){c3::profile=true;continue;}
#endif
#ifdef CAFA_CORE_III_NEXT
 if(a=="--float-sieve"){c3::integer_sieve=false;continue;}if(a=="--unblocked-sieve"){c3::cache_blocked=false;continue;}if(a=="--gaussian"){c3::use_lanczos=false;continue;}
 if(a=="--batch-multiplier"){c3::batch_multiplier=parse_num(val(),1,8);continue;}
 if(a=="--sieve-half"){c3::half_interval=parse_num(val(),4096,524288);continue;}
 if(a=="--bucket-size"){c3::bucket=parse_num(val(),1024,65536);if(c3::bucket&(c3::bucket-1))throw std::invalid_argument("bucket size must be power of two");continue;}
#endif
 #ifdef CAFA_CORE_III_FAST
 if(a=="--no-pipeline"){c3::pipeline=false;continue;}if(a=="--no-fast-roots"){c3::fast_roots=false;continue;}
 if(a=="--score-scale"){auto v=parse_num(val(),128,256);if(v!=128&&v!=256)throw std::invalid_argument("score scale must be 128 or 256");c3::scale=float(v);continue;}
 if(a=="--sieve-tighten"){c3::score_bias_quarters=-int(parse_num(val(),0,8));continue;}
 if(a=="--sieve-slack"){c3::score_bias_quarters=int(parse_num(val(),0,8));continue;}
 if(a=="--lp-multiplier"){c3::lp_multiplier=parse_num(val(),16,128);continue;}
 if(a=="--single-lp-multiplier"){c3::single_lp_multiplier=parse_num(val(),16,128);continue;}
 if(a=="--no-early-lanczos"){c3::early_lanczos=false;continue;}if(a=="--no-structured-filter"){c3::structured=false;continue;}
 if(a=="--lanczos-threads"){c3::lanczos_threads=parse_num(val(),1,16);continue;}
#endif
 #ifdef CAFA_CORE_III_PERIODIC
 if(a=="--no-wheel"){c3::periodic_wheel=false;continue;}
 if(a=="--wheel-prime"){auto v=parse_num(val(),3,11);if(v!=3&&v!=5&&v!=7&&v!=11)throw std::invalid_argument("wheel prime must be 3,5,7,11");c3::wheel_prime=v;continue;}
 if(a=="--gmp-lift"){c3::native_lift=false;continue;}
 if(a=="--full-log"){c3::quick_log=false;continue;}
 if(a=="--saturating-add"){c3::bounded_add=false;continue;}
#endif
 #ifdef CAFA_CORE_III_MATH
 if(a=="--family-trials"){c3::family_trials=parse_num(val(),1,64);continue;}
 if(a=="--no-two-powers"){c3::two_powers=false;continue;}
 if(a=="--no-filter-probe"){c3::filter_probe=false;continue;}
 if(a=="--strict-cofactors"){c3::fast_cofactor=false;continue;}
 if(a=="--dlp-effort"){auto n=parse_num(val(),64,4096);if(n&(n-1))throw std::invalid_argument("DLP effort must be power of two");c3::dlp_effort=n;continue;}
 if(a=="--pilot-bound"){c3::pilot_bound_override=parse_num(val(),1000,1000000);continue;}
 if(a=="--adaptive-pilot"){c3::adaptive_pilot=true;continue;}
#endif
 #ifdef CAFA_CORE_III_LP
 if(a=="--triple-large-prime"){c3::triple_large_prime=true;continue;}
 if(a=="--triple-span"){c3::triple_span=parse_num(val(),2,16);continue;}
 if(a=="--lp-width-cap"){c3::lp_width_cap=parse_num(val(),8,128);continue;}
 if(a=="--filter-probe"){c3::filter_probe=true;continue;}
#endif
 #ifdef CAFA_CORE_IV
 if(a=="--c4-stage1-reuse"){c4::stage1_reuse=true;continue;}
 if(a=="--c4-stage2-reuse"){c4::stage2_reuse=true;continue;}
 if(a=="--c4-deep"){c4::deep_search=true;continue;}
 if(a=="--c4-curves"){c4::curves_per_stage=parse_num(val(),1,256);c4::curves_override=true;continue;}
 if(a=="--c4-stages"){c4::stages=parse_num(val(),1,3);continue;}
 if(a=="--c4-cache-sieve"){c4::cache_sieve=true;continue;}
 if(a=="--c4-cache-inner"){c4::cache_inner=parse_num(val(),1024,32768);if(c4::cache_inner&(c4::cache_inner-1))throw std::invalid_argument("cache inner size must be a power of two");continue;}
 if(a=="--c4-cache-small"){c4::cache_small_prime=parse_num(val(),31,16384);continue;}
 if(a=="--c4-simd"){c4::sieve_kernel=c4::parse_kernel(val());continue;}
 if(a=="--c4-simd-prime"){c4::simd_prime=parse_num(val(),2,31);continue;}
 if(a=="--c4-tune-base"){c4::tune_base=true;c4::adaptive_resources=true;c4::smart_resources=true;c4::balanced_sieve=true;continue;}
 if(a=="--c4-pilot-positions"){c4::tune_pilot_positions=parse_num(val(),1048576,10000000000ULL);continue;}
 if(a=="--c4-adaptive"){c4::adaptive_resources=true;c4::smart_resources=true;c4::balanced_sieve=true;continue;}
 if(a=="--c4-ecm-ms"){c4::resource_ecm_ms=parse_num(val(),0,3600000);continue;}
 if(a=="--c4-smart"){c4::smart_resources=true;c4::balanced_sieve=true;continue;}
 if(a=="--c4-total-curves"){c4::total_curve_budget=parse_num(val(),0,100000);continue;}
 if(a=="--c4-balanced"){c4::balanced_sieve=true;continue;}
 if(a=="--c4-probe"){c4::balanced_probe=parse_num(val(),0,64);continue;}
 if(a=="--c4-poly-prime"){c4::poly_prime_target=parse_num(val(),2000,65536);continue;}
 if(a=="--c4-sieve"){c4::extended_sieve=true;continue;}
#endif
 if(a=="--profile")profile=val();else if(a=="--threads")threads=parse_num(val(),1,16);else if(a=="--rho-steps")rho=parse_num(val(),0,1000000000);else if(a=="--sieve-positions")pos=parse_num(val(),0,1000000000000ULL);else if(a=="--factor-base")bound=parse_num(val(),1000,3000000);else if(a=="--checkpoint"){checkpoint=val();if(checkpoint.empty())throw std::invalid_argument("empty checkpoint path");}else if(a=="--require-complete")require=true;else if(a.starts_with("-"))throw std::invalid_argument("unknown option: "+a);else inputs.push_back(a);}
 #ifdef CAFA_CORE_II
 controller_auto=profile=="auto";
 controller_explicit_bound=bound!=0;controller_explicit_positions=pos!=UINT64_MAX;
 if(controller_auto&&!checkpoint.empty())throw std::invalid_argument("auto does not support checkpoint; select --profile extended");
 if(!controller_auto&&profile!="standard"&&profile!="balanced"&&profile!="extended")throw std::invalid_argument("invalid profile");
#else
 if(profile!="standard"&&profile!="balanced"&&profile!="extended")throw std::invalid_argument("invalid profile");
#endif
 #ifdef CAFA_CORE_III_LP
 if(c3::triple_large_prime&&!checkpoint.empty())throw std::invalid_argument("triple large-prime checkpoints are not supported");
#endif
 #ifdef CAFA_CORE_IV
 if(c4::cache_sieve&&(c4::sieve_kernel!=c4::SieveKernel::scalar||!c3::integer_sieve||!c3::cache_blocked))throw std::invalid_argument("c4-cache-sieve requires integer cache-blocked sieve and scalar marking (existing AVX2 roots/screening remain enabled)");
 if(c4::balanced_sieve&&(!controller_auto||!bound||pos==UINT64_MAX||!pos||c4::extended_sieve))throw std::invalid_argument("c4-balanced requires auto profile, explicit positive sieve-positions and factor-base; do not combine with c4-sieve");
 if(c4::extended_sieve&&(!controller_auto||!bound||pos==UINT64_MAX))throw std::invalid_argument("c4-sieve requires auto profile and explicit factor-base and sieve-positions");
#endif
 bool ext=profile=="extended";
 for(const char*k:{"CAFA_MEDIUM","CAFA_CHECKPOINT","CAFA_MATRIX_STATS","CAFA_THREADS","CAFA_OPT","CAFA_COLLECT_THREADS","CAFA_SPARSE_MATRIX","CAFA_BUCKET","CAFA_M","CAFA_LP","CAFA_SINGLE_LP","CAFA_SLACK","CAFA_ACCUM","CAFA_SIMD","CAFA_CO_SIMD"})unsetenv(k);
 setting_set("CAFA_OPT","33");setting_set("CAFA_M","65536");setting_set("CAFA_LP","32");setting_set("CAFA_SINGLE_LP","64");setting_set("CAFA_SLACK","0");setting_set("CAFA_COLLECT_THREADS",std::to_string(threads?threads:ext?4:1));setting_set("CAFA_THREADS","1");setting_set("CAFA_SPARSE_MATRIX","1");setting_set("CAFA_BUCKET",ext?"16384":"0");setting_set("CAFA_ACCUM",ext?"1":"0");setting_set("CAFA_SIMD","0");setting_set("CAFA_CO_SIMD","0");if(profile=="balanced")setting_set("CAFA_MEDIUM","2");
#ifdef CAFA_CORE_II
 if(profile=="standard")setting_set("CAFA_MEDIUM","2");
 setting_set("CAFA_BUCKET","16384");setting_set("CAFA_ACCUM","1");
 setting_set("CAFA_COLLECT_THREADS",std::to_string(threads?threads:4));c2_auto_bound=bound==0&&!controller_auto;
#endif
#ifdef CAFA_CORE_III_NEXT
 setting_set("CAFA_M",std::to_string(c3::half_interval));setting_set("CAFA_BUCKET",std::to_string(c3::bucket));
#ifdef CAFA_CORE_III_FAST
 setting_set("CAFA_LP",std::to_string(c3::lp_multiplier));setting_set("CAFA_SINGLE_LP",std::to_string(c3::single_lp_multiplier));
#endif
#endif
if(!checkpoint.empty())setting_set("CAFA_CHECKPOINT",checkpoint);
 qs_positions=pos!=UINT64_MAX?pos:ext?4500000000ULL:469762048ULL;qs_bound=bound?bound:ext?1000000:250000;qs_first=ext;qs_partial=true;siqs_on=2;ecm_bound=ext?0:10000;ecm_bound2=ext?0:100000;ecm_curves=ext?0:16;ecm_mode=policy=0;
#ifdef CAFA_CORE_II
 if(controller_auto){qs_positions=pos!=UINT64_MAX?pos:4500000000ULL;qs_bound=bound?bound:1000000;}
#endif
 bool all=true;
 auto run=[&](const std::string&t){if(t.empty()||t.size()>1234||!std::all_of(t.begin(),t.end(),[](char c){return c>='0'&&c<='9';}))throw std::invalid_argument("expected decimal integer >=2, at most 4096 bits");Z n;if(n.set_str(t,10)!=0||n<2||width(n)>4096)throw std::invalid_argument("input out of range");Stats s;qs_stats={};ec_ops=0;action_counts.fill(0);
#ifdef CAFA_CORE_II
 controller_events.clear();
#endif
#ifdef CAFA_CORE_III
 c3::reset();
#endif
#ifdef CAFA_CORE_III_NEXT
 c3::reset_next();
#endif
#ifdef CAFA_CORE_III_FAST
 c3::reset_fast();
#endif
#ifdef CAFA_CORE_III_MATH
 c3::reset_math();
#endif
#ifdef CAFA_CORE_III_LP
 c3::reset_lp();
#endif
#ifdef CAFA_CORE_IV
 c4::reset();
#endif
auto start=std::chrono::steady_clock::now();auto out=universal(n,rho,true,s);auto end=std::chrono::steady_clock::now();bool complete=std::all_of(out.begin(),out.end(),[](const Piece&p){return p.status>0;});bool proven=complete&&std::all_of(out.begin(),out.end(),[](const Piece&p){return p.status==2;});all&=complete;
 std::cout<<"{\"n\":\""<<n<<"\",\"status\":\""<<(proven?"complete_proven":complete?"complete_probable":"unresolved")<<"\",\"factors\":[";for(size_t i=0;i<out.size();++i){if(i)std::cout<<',';std::cout<<"{\"value\":\""<<out[i].n<<"\",\"status\":\""<<(out[i].status==2?"prime":out[i].status==1?"probable_prime":"unresolved_composite")<<"\"}";}std::cout<<"],\"elapsed_us\":"<<std::chrono::duration<double,std::micro>(end-start).count()<<",\"rho_steps\":"<<s.steps<<",\"multiprecision_chunk_minors\":"<<s.minors<<",\"multiprecision_chunk_hits\":"<<s.hits<<",\"sieve_positions\":"<<qs_stats.positions<<",\"relations\":"<<qs_stats.relations;
#ifdef CAFA_CORE_II
 if(controller_auto){std::cout<<",\"controller\":{\"mode\":\"auto\",\"native_calls\":"<<s.native<<",\"fermat_hits\":"<<s.fermat<<",\"pm1_hits\":"<<s.pm1<<",\"ecm_curves\":"<<s.curves<<",\"ecm_hits\":"<<s.ecm<<",\"attempts\":[";
 for(size_t i=0;i<controller_events.size();++i){const auto&e=controller_events[i];if(i)std::cout<<',';std::cout<<"{\"engine\":\""<<e.engine<<"\",\"bits\":"<<e.bits<<",\"budget\":"<<e.budget<<",\"factor_base\":"<<e.factor_base<<",\"positions\":"<<e.positions<<",\"relations\":"<<e.relations<<",\"factor_base_size\":"<<e.factor_base_size<<",\"projected_positions\":"<<e.projected_positions<<",\"progress_samples\":"<<e.progress_samples<<",\"workers\":"<<e.workers<<",\"curve_offset\":"<<e.curve_offset<<",\"estimated_wave_us\":"<<e.estimated_wave_us<<",\"estimated_total_us\":"<<e.estimated_total_us<<",\"stop_reason\":\""<<e.stop_reason<<"\",\"elapsed_us\":"<<e.elapsed_us<<",\"hit\":"<<(e.hit?"true":"false")<<'}';}std::cout<<"]}";}
#endif
 #ifdef CAFA_CORE_III
 if(c3::profile)c3::write(std::cout);
#endif
#ifdef CAFA_CORE_III_NEXT
 std::cout<<",\"core3_next\":{\"integer_sieve\":"<<(c3::integer_sieve?"true":"false")<<",\"lanczos_available\":"<<
#ifdef CAFA_HAVE_BLANCZOS
 "true"
#else
 "false"
#endif
 <<",\"cache_blocked\":"<<((c3::integer_sieve&&c3::cache_blocked)?"true":"false")<<",\"lanczos_calls\":"<<c3::lanczos_calls<<",\"lanczos_valid\":"<<c3::lanczos_valid<<",\"lanczos_fallbacks\":"<<c3::lanczos_fallbacks<<",\"lanczos_ns\":"<<c3::lanczos_ns<<",\"batch_multiplier\":"<<c3::batch_multiplier<<'}';
#endif
 #ifdef CAFA_CORE_III_FAST
 std::cout<<",\"core3_fast\":{\"pipeline\":"<<(c3::pipeline?"true":"false")<<",\"queued_jobs\":"<<c3::queued_jobs<<",\"discarded_jobs\":"<<c3::discarded_jobs<<",\"score_scale\":"<<c3::scale<<",\"score_bias_quarters\":"<<c3::score_bias_quarters<<",\"lp_multiplier\":"<<c3::lp_multiplier<<",\"filtered_rows\":"<<c3::filtered_rows<<",\"filtered_cols\":"<<c3::filtered_cols<<",\"filtered_nonzeros\":"<<c3::filtered_nonzeros<<'}';
#endif
 #ifdef CAFA_CORE_III_PERIODIC
 std::cout<<",\"core3_periodic\":{\"wheel\":"<<(c3::periodic_wheel?"true":"false")<<",\"wheel_prime\":"<<c3::wheel_prime<<",\"native_lift\":"<<(c3::native_lift?"true":"false")<<",\"quick_log\":"<<(c3::quick_log?"true":"false")<<",\"bounded_add\":"<<(c3::bounded_add?"true":"false")<<'}';
#endif
 #ifdef CAFA_CORE_III_MATH
 std::cout<<",\"core3_math\":{\"family_trials\":"<<c3::family_trials<<",\"families\":"<<c3::families<<",\"family_options\":"<<c3::family_options<<",\"mean_family_score\":"<<(c3::families?c3::family_score_sum/c3::families:0.)<<",\"two_powers\":"<<(c3::two_powers?"true":"false")<<",\"filter_probes\":"<<c3::filter_probes<<",\"early_probe_hits\":"<<c3::early_probe_hits<<",\"fast_cofactor\":"<<(c3::fast_cofactor?"true":"false")<<",\"dlp_effort\":"<<c3::dlp_effort<<",\"pilot_bound_override\":"<<c3::pilot_bound_override<<",\"adaptive_pilot\":"<<(c3::adaptive_pilot?"true":"false")<<",\"candidates\":"<<qs_stats.candidates<<",\"dlp_edges\":"<<qs_stats.dlp_edges<<",\"dlp_cycles\":"<<qs_stats.dlp_cycles<<",\"dlp_splits\":"<<qs_stats.dlp_splits<<'}';
#endif
 #ifdef CAFA_CORE_III_LP
 std::cout<<",\"core3_lp\":{\"triple_enabled\":"<<(c3::triple_large_prime?"true":"false")<<",\"triple_span\":"<<c3::triple_span<<",\"triple_accepted\":"<<c3::triple_seen<<",\"lp_stored\":"<<c3::lp_stored<<",\"lp_dependencies\":"<<c3::lp_dependencies<<",\"lp_dropped\":"<<c3::lp_dropped<<",\"lp_reductions\":"<<c3::lp_reductions<<'}';
#endif
 #ifdef CAFA_CORE_IV
 std::cout<<",\"core4\":{\"campaigns\":"<<c4::campaigns<<",\"cache_sieve\":"<<(c4::cache_sieve?"true":"false")<<",\"cache_inner\":"<<c4::cache_inner<<",\"cache_small_prime\":"<<c4::cache_small_prime<<",\"simd_requested\":\""<<c4::kernel_name(c4::sieve_kernel)<<"\",\"simd_selected\":\""<<c4::kernel_name(c4::active_kernel())<<"\",\"simd_prime\":"<<c4::simd_prime<<",\"avx2_available\":"<<(c4::have_avx2()?"true":"false")<<",\"avx512_available\":"<<(c4::have_avx512()?"true":"false")<<",\"tune_base\":"<<(c4::tune_base?"true":"false")<<",\"tune_trials\":"<<c4::tune_trials<<",\"tune_spent_positions\":"<<c4::tune_spent_positions<<",\"tune_selected_bound\":"<<c4::tune_selected_bound<<",\"tune_pilot_positions\":"<<c4::tune_pilot_positions<<",\"adaptive_resources\":"<<(c4::adaptive_resources?"true":"false")<<",\"ecm_budget_ms\":"<<c4::resource_ecm_ms<<",\"ecm_spent_us\":"<<c4::resource_ecm_us<<",\"ecm_remaining_us\":"<<c4::ecm_time_left()<<",\"resource_waves\":"<<c4::resource_waves<<",\"resource_deferred\":"<<c4::resource_deferred<<",\"smart_resources\":"<<(c4::smart_resources?"true":"false")<<",\"total_curve_budget\":"<<c4::total_curve_budget<<",\"curves_remaining\":"<<c4::remaining_work(c4::total_curve_budget,s.curves)<<",\"positions_remaining\":"<<c4::remaining_work(qs_positions,qs_stats.positions)<<",\"balanced_sieve\":"<<(c4::balanced_sieve?"true":"false")<<",\"balanced_probe\":"<<c4::balanced_probe<<",\"poly_prime_target\":"<<c4::poly_prime_target<<",\"stage1_reuse\":"<<(c4::stage1_reuse?"true":"false")<<",\"stage2_reuse\":"<<(c4::stage2_reuse?"true":"false")<<",\"curves_started\":"<<c4::curves_started<<",\"curves_cancelled\":"<<c4::curves_cancelled<<",\"curves_skipped\":"<<c4::curves_skipped<<",\"curves_completed\":"<<c4::curves_completed<<",\"curve_ops\":"<<c4::curve_ops<<",\"stage2_pairs\":"<<c4::stage2_pairs<<",\"stage2_success\":"<<c4::stage2_success<<",\"ecm_ns\":"<<c4::ecm_ns<<",\"curves_per_stage\":"<<c4::curves_per_stage<<",\"deep_search\":"<<(c4::deep_search?"true":"false")<<",\"curves_override\":"<<(c4::curves_override?"true":"false")<<",\"stage_curve_budgets\":["<<c4::count_for(0)<<','<<c4::count_for(1)<<','<<c4::count_for(2)<<"],\"stages\":"<<c4::stages<<",\"extended_sieve\":"<<(c4::extended_sieve?"true":"false")<<'}';
#endif
 std::cout<<"}\n";};
 if(inputs.empty()){std::string t;while(std::cin>>t)run(t);if(std::cin.bad())throw std::runtime_error("stdin read failure");}else for(auto&t:inputs)run(t);return require&&!all?3:0;
 }catch(const std::invalid_argument&e){std::cerr<<"input error: "<<e.what()<<'\n';return 2;}catch(const std::exception&e){std::cerr<<"engine error: "<<e.what()<<'\n';return 1;}}
