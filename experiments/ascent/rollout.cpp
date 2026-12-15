// Offline search only. Cache each legal opportunity, then replay the selected
// actions sequentially. Future losses are used only for the final objective.
#include <algorithm>
#include <array>
#include <cmath>
#include <vector>
#include <iostream>
#include <fstream>
#include <string>
using namespace std;
constexpr int F=45;
using Vec=array<float,F>;
struct Alert{int lo,hi,t,x,severity,like,due;};
struct Pkg{vector<int> r;vector<Alert> a;vector<int> pop;};
struct Action{Vec f;int delta, latest;};
struct Choice{int id,offset,base;};
struct Scenario{
 int D,base=0;vector<int> cap,initial;
 vector<vector<Choice>> opportunities;
 vector<Action> moves;
 Scenario(string file){
    ifstream in(file);
    int P,I;in>>D>>P>>I;if(!in)throw runtime_error(file);
    cap.resize(D);opportunities.resize(D);
    for(auto&z:cap)in>>z;
    vector<vector<int>> cfg(I,vector<int>(D));
    for(auto&r:cfg)for(auto&z:r)in>>z;
    vector<Pkg> pkgs(P);
    for(auto& p:pkgs){
        int n,m;in>>n>>m;p.r.resize(n);p.a.resize(m);p.pop.resize(D);
        for(int&z:p.r)in>>z;
        for(auto& a:p.a)in>>a.lo>>a.hi>>a.t>>a.x>>a.severity>>a.like>>a.due;
    }
    int K;in>>K;
    vector<array<int,5>> paths(K);
    for(auto &r:paths){for(auto&v:r)in>>v;for(int t=r[2];t<r[3];t++)pkgs[r[1]].pop[t]++;}
    for(auto [i,p,a,b,v]:paths){
        auto &pkg=pkgs[p];auto& hist=pkg.r;
        int id=initial.size();initial.push_back(v);
        int n=int(hist.size());
        vector<int> cum(n);
        for(int t=b-1;t>=a;t--){
            int c=cfg[i][t]/128,mask=cfg[i][t]%128,wd=t%7;
            int mx=upper_bound(hist.begin(),hist.end(),t)-hist.begin()-1;
            int count=0,partial=0,remain=0;
            for(auto& u:pkg.a)if(u.t<=t){
                count++;
                int x=u.x<=t?10:1;
                // Conservative approximation to arrival time after external deploys.
                int cost=u.severity*c*x*(t>max(u.t,a)+u.due?5:1);
                for(int j=max(v,u.lo);j<=min(mx,u.hi);j++)cum[j]+=cost;
                if(u.lo<=mx&&mx<=u.hi){partial=1;remain+=u.severity*x*c;}
            }
            if(!count||v==mx||!(mask>>wd&1))continue;
            int wait=8,cheap=10,num=0;
            for(int k=1;k<=7;k++)if(mask>>((wd+k)%7)&1){
                num++;wait=min(wait,k);if((wd+k)%7<5)cheap=min(cheap,k);
            }
            int off=moves.size();bool any=false;
            int lastStart=upper_bound(hist.begin(),hist.end(),a)-hist.begin()-1;
            for(int j=v;j<=mx;j++){
                moves.push_back({{},cum[mx]-cum[j],mx});
                Vec &f=moves.back().f;
                f[0]=-1e15;
                if(j==mx||(j!=v&&j<lastStart))continue;
                double today=0,week=0,horizon=0,later=0,active=0,over=0,pre=0,proba=0;
                int closes=0,near=200;
                for(auto &u:pkg.a)if(u.t<=t){
                    int sign=int(u.lo<=j&&j<=u.hi)-int(u.lo<=mx&&mx<=u.hi);
                    if(!sign)continue;
                    if(sign>0)closes++;
                    int age=t-u.t,due=sign>0?max(u.t,a)+u.due-t:u.due;
                    double risk=u.severity*c*(u.x<=t?10:1)*sign;
                    double expect=risk*(u.x<=t?1:1+3.15*u.like*.001/(1+age/3.));
                    auto factor=[&](double h){return 1+4*clamp((h-1-due)/h,0.,1.);};
                    today+=risk*factor(1);
                    week+=expect*factor(wait+6)*(due<0?1.7:1.);
                    horizon+=expect*factor(21);later+=expect*factor(36);
                    if(u.x<=t)active+=risk*factor(1);
                    if(due<0)over+=risk*5;
                    if(due>=0&&due<wait)pre+=risk;
                    proba+=expect-risk;
                    if(sign>0)near=min(near,due);
                }
                if(!closes)continue;
                any=true;
                double freq=(count+pkg.pop[t]*.07)/(t+21);
                double discount=partial?(max(2,wait)+1.)/(max(2,wait)+11.):1;
                double prior=week*(1+.06*(wait-1))*(cheap==10?2.3:1.)*discount*
                    (1-.35*min(1.,count/20.))/(1+.6*freq);
                f[0]=asinh(prior/100.);f[1]=asinh(today/300.);
                f[2]=asinh(horizon/450.);f[3]=asinh(later/700.);
                f[4]=active/max(100.,today);f[5]=over/max(100.,today);
                f[6]=pre/max(100.,today);f[7]=proba/max(100.,today);
                f[8]=partial;f[9]=partial*(wait-4)/3.;f[10]=log1p(remain/300.);
                f[11]=wait/7.;f[12]=cheap==10;f[13]=(cheap-wait)/7.;
                f[14]=num==1;f[15]=num==7;f[16]=(c-3)/2.;f[17]=min(1.,freq);
                f[18]=pkg.pop[t]/100.;f[19]=min(1.,count/20.);
                f[20]=log(double(closes));f[21]=min(1.,(mx-j)/6.);
                f[22]=double(mx-j)/(mx+1);
                double end=clamp((t-69)/20.,0.,1.);
                f[23]=end*(cheap==10);f[24]=end*partial;f[25]=end*(wait-1)/6.;
                double pop=pkg.pop[t]/100.,life=min(1.,t/30.);
                f[26]=pop*pop;f[27]=pop*((c-3)/2.);f[28]=pop*(wait-1)/6.;
                f[29]=partial*pop;f[30]=partial*(cheap==10);
                f[31]=partial*asinh(today/500.);f[32]=partial*(5-c)/4.;
                f[33]=(cheap==10)*asinh(today/500.);
                f[34]=(wait-1)/6.*asinh(today/500.);
                f[35]=life*pop;f[36]=life*(c-3)/2.;
                f[37]=end*pop;f[38]=end*asinh(today/500.);
                f[39]=end*asinh(later/700.);
                f[40]=(wd>=5&&cheap==1);f[41]=(wd==4&&wait<=2);
                f[42]=near<0?0:clamp((14.-near)/14.,0.,1.);
                f[43]=min(1.,(mx-j)/4.)*pop;f[44]=clamp((10.-t)/10.,0.,1.)*pop;
            }
            if(any)opportunities[t].push_back({id,off,v});else moves.resize(off);
        }
        base+=cum[v];
    }
 }
 int score(const Vec &params)const{
    vector<int> current(initial);
    struct Rank{float value;int id,index;};
    vector<Rank> order;order.reserve(1000);
    int loss=base;
    for(int t=0;t<D;t++){
        order.clear();
        for(auto &c:opportunities[t]){
            int k=c.offset+current[c.id]-c.base;
            const auto& f=moves[k].f;
            if(f[0]<-1e10)continue;
            float v=0;for(int j=0;j<F;j++)v+=params[j]*f[j];
            order.push_back({v,c.id,k});
        }
        int n=min<int>(order.size(),cap[t]);
        if(n<int(order.size()))nth_element(order.begin(),order.begin()+n,order.end(),[](auto &x,auto &y){
            return x.value>y.value||(x.value==y.value&&x.id<y.id);
        });
        for(int j=0;j<n;j++){
            auto &choice=order[j];auto &act=moves[choice.index];
            current[choice.id]=act.latest;loss+=act.delta;
        }
    }
    return loss;
 }
};
int main(int argc,char**argv){
    int n=stoi(argv[1]);vector<Scenario> worlds;
    for(int i=0;i<n;i++)worlds.emplace_back("cache/world"+to_string(320001+i));
    int a,b;
    while(cin>>a>>b){
        vector<Vec> params(a);vector<int> idx(b),loss(a*b);
        for(int &i:idx)cin>>i;
        for(auto &r:params)for(auto &x:r)cin>>x;
        #pragma omp parallel for schedule(dynamic)
        for(int j=0;j<a*b;j++)loss[j]=worlds[idx[j%b]].score(params[j/b]);
        for(int z:loss)cout<<z<<" ";
        cout<<endl;
    }
}
