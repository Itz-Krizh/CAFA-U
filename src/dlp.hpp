// Bounded cofactor splitting and spanning-forest cycle recovery.
// All residual factors must be verified; missed splits are discarded.
static U dlp_split(U n,unsigned effort=256){
 U r=root(n);if(W(r)*r==n)return r;
 if(!(n&1))return 2;
 Mod<true,true> m(n);U seed=n;
 for(int attempt=0;attempt<2;++attempt){U y=m.enc(1+rng(seed)%(n-1)),c=m.enc(1+rng(seed)%(n-1));auto step=[&](U x){return add(m.mul(x,x),c,n);};
 for(U len=1;len<=effort;len*=2){U x=y;for(U j=0;j<len;++j)y=step(y);for(U j=0;j<len;j+=32){U old=y,q=m.one,k=std::min<U>(32,len-j);for(U i=0;i<k;++i){y=step(y);q=m.mul(q,diff(x,y));}U d=std::gcd(q,n);if(d>1&&d<n)return d;if(d==n){for(U i=0;i<k;++i){old=step(old);d=std::gcd(diff(x,old),n);if(d>1&&d<n)return d;}goto next;}}}next:;}
 return 0;
}
struct LPForest {
 unsigned vertex_cap=400000,edge_cap=300000;
 struct Edge{unsigned a,b;QRel rel;};
 std::unordered_map<U,unsigned> ids;std::vector<U> labels;std::vector<unsigned> parent,size,up,upedge,depth;std::vector<std::vector<unsigned>> adj;std::vector<Edge> edges;
 unsigned id(U p){auto [it,newid]=ids.emplace(p,ids.size());if(newid){labels.push_back(p);parent.push_back(it->second);size.push_back(1);adj.emplace_back();up.push_back(it->second);upedge.push_back(UINT_MAX);depth.push_back(0);}return it->second;}
 unsigned find(unsigned x){while(parent[x]!=x){parent[x]=parent[parent[x]];x=parent[x];}return x;}
 template<class Submit> Z insert(U p,U q,QRel r,const Z&n,QSStats&s,Submit submit){
 if(ids.size()>vertex_cap||edges.size()>edge_cap)return 0;
 unsigned a=id(p),b=id(q),ra=find(a),rb=find(b);
 if(ra!=rb){if(size[ra]<size[rb]){std::swap(ra,rb);std::swap(a,b);}parent[rb]=ra;size[ra]+=size[rb];unsigned e=edges.size();
 std::vector<std::array<unsigned,3>> todo{{b,a,e}};while(!todo.empty()){auto [v,prev,via]=todo.back();todo.pop_back();up[v]=prev;upedge[v]=via;depth[v]=depth[prev]+1;for(unsigned j:adj[v]){auto&z=edges[j];unsigned next=z.a==v?z.b:z.a;if(next!=prev)todo.push_back({next,v,j});}}
 adj[a].push_back(e);adj[b].push_back(e);edges.push_back({a,b,std::move(r)});return 0;}
 // Each vertex on a simple forest cycle occurs twice in the edge product.
 // Walk both ancestor paths; multiply each departed vertex and the LCA once.
 bool double_edge=p!=1&&q!=1;
 auto include_vertex=[&](unsigned v){if(labels[v]!=1)r.extra=r.extra*static_cast<unsigned long>(labels[v])%n;};
 auto advance=[&](unsigned&v){include_vertex(v);auto&z=edges[upedge[v]];double_edge|=labels[z.a]!=1&&labels[z.b]!=1;r.x=r.x*z.rel.x%n;r.parity^=z.rel.parity;r.exp.insert(r.exp.end(),z.rel.exp.begin(),z.rel.exp.end());v=up[v];};
 while(a!=b){if(depth[a]>=depth[b])advance(a);else advance(b);}include_vertex(a);
 ++s.pairs;if(double_edge)++s.dlp_cycles;return submit(std::move(r));
 }
};
