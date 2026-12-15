// Offline certificate only. Minimize each trajectory plus nonnegative slot prices.
#include <algorithm>
#include <iostream>
#include <vector>
#include <cmath>
using namespace std;
struct Row {int t, n,open; vector<int> loss;};
int main(){
 int D,N;cin>>D>>N;vector<int> cap(D),price(D),count(D);
 for(auto &i:cap)cin>>i;
 vector<vector<Row>> paths(N);
 for(auto &path:paths){
    int n;cin>>n;path.resize(n);
    for(auto &r:path){
        cin>>r.t>>r.open>>r.n;r.loss.resize(r.n);
        for(auto &l:r.loss)cin>>l;
    }
 }
 long long best=0,init=0;
 for(int iter=0;iter<450;iter++){
    fill(count.begin(),count.end(),0);
    long long total=0;
    for(auto &path:paths){
        int n=path.back().n;
        vector<long long> dp(n,0);
        vector<int> next(path.size()*n);
        for(int k=int(path.size())-1;k>=0;k--){
            Row &r=path[k]; long long opt=1LL<<55;int idx=-1;
            for(int j=r.n-1;j>=0;j--){
                long long stay=r.loss[j]+dp[j];
                if(stay<opt){opt=stay;idx=j;}
                if(r.open&&opt+price[r.t]<stay){
                    dp[j]=opt+price[r.t];next[k*n+j]=idx;
                }else{dp[j]=stay;next[k*n+j]=j;}
            }
        }
        total+=dp[0]; int v=0;
        for(int k=0;k<(int)path.size();k++){
            int j=next[k*n+v];
            if(j!=v)++count[path[k].t];
            v=j;
        }
    }
    for(int t=0;t<D;t++)total-=1LL*price[t]*cap[t];
    if(!iter)init=total;
    best=max(best,total);
    for(int t=0;t<D;t++){
        double diff=double(count[t]-cap[t])/max(1,cap[t]);
        price[t]=max(0,price[t]+int(5000*min(1.,diff)/pow(iter+1,.72)*(1.-iter/450.)));
    }
 }
 cout<<init<<" "<<best<<endl;
}
