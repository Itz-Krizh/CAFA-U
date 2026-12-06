#pragma once
#include <algorithm>
#include <array>
#include <cerrno>
#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <spawn.h>
#include <signal.h>
#include <sys/wait.h>
#include <thread>
#include <unistd.h>
#include <vector>
extern char **environ;
namespace c3 {
struct Scratch {
 int fd=-1;
 Scratch(){char path[]="/tmp/cafa-lanczos-XXXXXX";fd=mkstemp(path);if(fd>=0)unlink(path);}
 ~Scratch(){if(fd>=0)close(fd);}
 Scratch(const Scratch&)=delete;
 Scratch& operator=(const Scratch&)=delete;
};
inline bool transfer(int fd,void* buffer,size_t bytes,bool writing){
 auto* p=static_cast<char*>(buffer);
 while(bytes){ssize_t n=writing ? ::write(fd,p,bytes) : ::read(fd,p,bytes);
  if(n<0&&errno==EINTR)continue;
  if(n<=0)return false;
  p+=n;bytes-=size_t(n);
 }
 return true;
}
// Isolate upstream fatal exits, diagnostic stdout and unbounded randomized
// restarts. The parent retains the matrix and can fall back to Gaussian.
inline unsigned solve_external(const std::vector<uint32_t>& coords,unsigned rows,std::vector<uint64_t>& masks,unsigned threads){
 Scratch in,out;if(in.fd<0||out.fd<0)return 0;
 std::array<uint64_t,3> h{rows,masks.size(),coords.size()};
 if(!transfer(in.fd,h.data(),sizeof(h),true)||!transfer(in.fd,const_cast<uint32_t*>(coords.data()),coords.size()*sizeof(uint32_t),true)||lseek(in.fd,0,SEEK_SET)<0)return 0;
 std::error_code ec;auto self=std::filesystem::read_symlink("/proc/self/exe",ec);if(ec)return 0;
 std::string exe=(self.parent_path()/"cafa-lanczos-worker").string();
 std::string limit="OMP_THREAD_LIMIT="+std::to_string(threads);
 std::vector<char*> env;for(char** p=environ;*p;++p)if(std::strncmp(*p,"OMP_THREAD_LIMIT=",17)!=0)env.push_back(*p);
 env.push_back(limit.data());env.push_back(nullptr);
 char* argv[]={exe.data(),nullptr};posix_spawn_file_actions_t act;
 if(posix_spawn_file_actions_init(&act))return 0;
 int err=posix_spawn_file_actions_adddup2(&act,in.fd,STDIN_FILENO);
 if(!err)err=posix_spawn_file_actions_adddup2(&act,out.fd,STDOUT_FILENO);
 pid_t pid=0;if(!err)err=posix_spawn(&pid,exe.c_str(),&act,nullptr,argv,env.data());
 posix_spawn_file_actions_destroy(&act);if(err)return 0;
 auto deadline=std::chrono::steady_clock::now()+std::chrono::seconds(45);int status=0;
 while(true){pid_t r=waitpid(pid,&status,WNOHANG);if(r==pid)break;
  if(r<0&&errno!=EINTR)return 0;
  if(std::chrono::steady_clock::now()>=deadline){kill(pid,SIGKILL);while(waitpid(pid,&status,0)<0&&errno==EINTR){}return 0;}
  std::this_thread::sleep_for(std::chrono::milliseconds(5));
 }
 if(!WIFEXITED(status)||WEXITSTATUS(status)!=0||lseek(out.fd,0,SEEK_SET)<0)return 0;
 uint32_t count=0;if(!transfer(out.fd,&count,sizeof(count),false)||count>64||!transfer(out.fd,masks.data(),masks.size()*sizeof(uint64_t),false))return 0;
 return count;
}
}
