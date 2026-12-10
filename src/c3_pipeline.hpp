#pragma once
#include <condition_variable>
#include <deque>
#include <future>
#include <mutex>
#include <memory>
#include <utility>
#include <thread>
#include <vector>
#include <stdexcept>
namespace c3 {
template<class Result> class Pool {
 std::mutex lock;std::condition_variable ready;
 std::deque<std::packaged_task<Result()>> queue;
 std::vector<std::thread> workers;
 bool closing=false;
 void stop(){
  {std::lock_guard<std::mutex> g(lock);closing=true;}ready.notify_all();
  for(auto& w:workers)if(w.joinable())w.join();
 }
 public:
 explicit Pool(unsigned n){
  try{for(unsigned i=0;i<n;++i)workers.emplace_back([this]{
   for(;;){std::packaged_task<Result()> task;
    {std::unique_lock<std::mutex> g(lock);ready.wait(g,[&]{return closing||!queue.empty();});
     if(queue.empty())return;task=std::move(queue.front());queue.pop_front();}
    task();
   }
  });}catch(...){stop();throw;}
 }
 ~Pool(){stop();}
 Pool(const Pool&)=delete;
 Pool& operator=(const Pool&)=delete;
 template<class F> std::future<Result> submit(F&& fn){
  std::packaged_task<Result()> task(std::forward<F>(fn));auto f=task.get_future();
  {std::lock_guard<std::mutex> g(lock);if(closing)throw std::logic_error("closed collector");queue.push_back(std::move(task));}
  ready.notify_one();return f;
 }
};
}
