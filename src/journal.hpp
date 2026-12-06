#pragma once
#include <filesystem>
#include <fstream>
#include <sstream>
#include <exception>
#include <sys/file.h>
#include <fcntl.h>
#include <unistd.h>
namespace fs=std::filesystem;
// Atomic per-polynomial files; exclusive writer per residual/configuration.
// Checksum guards accidental corruption, not adversarial modification.
class RelationJournal {
 fs::path dir; int lockfd=-1; bool enabled=false;
 uint64_t replayed=0,generated=0;
 static uint64_t checksum(const std::string&s){uint64_t h=14695981039346656037ULL;for(unsigned char c:s){h^=c;h*=1099511628211ULL;}return h;}
 static std::string read(const fs::path&p){std::ifstream in(p,std::ios::binary);if(!in)throw std::runtime_error("checkpoint open failed");std::ostringstream out;out<<in.rdbuf();if(in.bad())throw std::runtime_error("checkpoint read failed");return out.str();}
 static void write(const fs::path&p,const std::string&s){auto tmp=p;tmp+=".tmp";{std::ofstream out(tmp,std::ios::binary|std::ios::trunc);out.write(s.data(),s.size());out.close();if(!out)throw std::runtime_error("checkpoint write failed");}fs::rename(tmp,p);}
 fs::path file(uint64_t i)const{return dir/(std::to_string(i)+".rel");}
 public:
 RelationJournal(const char* root,const std::string& config,const Z&n){if(!root||!*root)return;dir=fs::path(root)/n.get_str();fs::create_directories(dir);lockfd=open((dir/"lock").c_str(),O_CREAT|O_RDWR,0600);if(lockfd<0)throw std::runtime_error("checkpoint lock open failed");try{if(flock(lockfd,LOCK_EX|LOCK_NB))throw std::runtime_error("checkpoint already in use");auto p=dir/"manifest";if(fs::exists(p)){if(read(p)!=config)throw std::runtime_error("checkpoint parameters differ; use a new directory");}else write(p,config);enabled=true;}catch(...){close(lockfd);lockfd=-1;throw;}}
 ~RelationJournal(){if(enabled)std::cerr<<"checkpoint replayed_positions="<<replayed<<" generated_positions="<<generated<<"\n";if(lockfd>=0)close(lockfd);}
 RelationJournal(const RelationJournal&)=delete;
 bool load(uint64_t i,std::string&out)const{if(!enabled||!fs::exists(file(i)))return false;auto all=read(file(i));auto sep=all.find('\n');if(sep==std::string::npos)throw std::runtime_error("checkpoint truncated");out=all.substr(sep+1);if(all.substr(0,sep)!=std::to_string(checksum(out)))throw std::runtime_error("checkpoint checksum mismatch");return true;}
 void save(uint64_t i,const std::string&data)const{if(enabled)write(file(i),std::to_string(checksum(data))+"\n"+data);}
 bool active()const{return enabled;}
 void note(bool replay,uint64_t len){(replay?replayed:generated)+=len;}
};
