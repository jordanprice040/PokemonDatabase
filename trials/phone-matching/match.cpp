// Browser build of the matcher's core: the same OpenCV calls as finder/vision.py, in the same order.
#include <emscripten.h>
#include <opencv2/core.hpp>
#include <opencv2/imgproc.hpp>
#include <opencv2/features.hpp>
#include <opencv2/geometry.hpp>
#include <opencv2/video/tracking.hpp>
#include <opencv2/core/utils/logger.hpp>
#include <wasm_simd128.h>
#include <set>
#include <map>
using namespace cv; using std::vector;
static const int W=590,H=860;
struct Pic{ Mat img; vector<KeyPoint> k; Mat d; };
struct Reg{ int photo=0,n=0; Mat M; Mat flat; Mat seen; double zoom=0; };
static std::map<int,Pic> P; static std::map<int,Reg> G; static int nextId=1;
// numbers that finder/vision.py names, filled from rules.json so a change there needs no new build
static double MIN_ART=12,WINDOW=11,PAT_POINTS=120,PAT_SHARE=.65,RIM=.045,INK[4]={185,260,90,170},TINT=36,PRINT=.005;
static Rect box(double l,double t,double r,double b){ int x=int(l*W),y=int(t*H); return Rect(x,y,int(r*W)-x,int(b*H)-y); }
static vector<Point2f> card(){ return {{0,0},{(float)W,0},{(float)W,(float)H},{0,(float)H}}; }
static void flatten(const Pic&p,const Mat&M,int n,double area,Reg&g){
  Mat f,s; warpPerspective(p.img,f,M,Size(W,H),INTER_LINEAR); f.convertTo(g.flat,CV_32F);
  warpPerspective(Mat(p.img.size(),CV_8U,Scalar(255)),s,M,Size(W,H),INTER_NEAREST); erode(s>0,g.seen,Mat::ones(5,5,CV_8U)); g.n=n; M.copyTo(g.M); g.zoom=std::sqrt(area/(W*H));
}
extern "C" {
EMSCRIPTEN_KEEPALIVE void tune(double*v){ MIN_ART=v[0]; WINDOW=v[1]; PAT_POINTS=v[2]; PAT_SHARE=v[3]; RIM=v[4]; for(int i=0;i<4;i++) INK[i]=v[5+i]; TINT=v[9]; PRINT=v[10]; }
EMSCRIPTEN_KEEPALIVE uint8_t* buf(int n){ return (uint8_t*)malloc(n); }
EMSCRIPTEN_KEEPALIVE void unbuf(uint8_t*p){ free(p); }
// pixels as the canvas gives them (RGBA). kind 0 = SIFT, 1 = ORB, 2 = the picture only, no points. asCard resizes to the reference frame.
EMSCRIPTEN_KEEPALIVE int load(uint8_t*px,int w,int h,int features,double contrast,int kind,int asCard){
  Mat a(h,w,CV_8UC4,px),b,g; cvtColor(a,b,COLOR_RGBA2BGR); Pic p; if(asCard&&(w!=W||h!=H)) resize(b,p.img,Size(W,H),0,0,INTER_AREA); else p.img=b;
  cvtColor(p.img,g,COLOR_BGR2GRAY);
  if(kind==2){} else if(kind==0) SIFT::create(features,3,contrast)->detectAndCompute(g,noArray(),p.k,p.d); else ORB::create(features,1.2f,10,31,0,2,ORB::HARRIS_SCORE,31,8)->detectAndCompute(g,noArray(),p.k,p.d);
  P[nextId]=p; return nextId++; }
EMSCRIPTEN_KEEPALIVE int descriptors(int id,uint8_t*o,int most){ Mat&d=P[id].d; int n=std::min(most,d.rows); memcpy(o,d.data,n*d.step[0]); return n; }       // OpenCV can find a few more than asked for when points tie
EMSCRIPTEN_KEEPALIVE double point_size(int id){ vector<float> v; for(auto&x:P[id].k) v.push_back(x.size); if(v.empty()) return 0; std::sort(v.begin(),v.end()); size_t h=v.size()/2; return v.size()%2?v[h]:(v[h-1]+v[h])/2; }       // the median one
EMSCRIPTEN_KEEPALIVE int out_of_focus(int ref,double by){ Pic p; GaussianBlur(P[ref].img,p.img,Size(),by); Mat g; cvtColor(p.img,g,COLOR_BGR2GRAY); SIFT::create(2500,3,.02)->detectAndCompute(g,noArray(),p.k,p.d); P[nextId]=p; return nextId++; }
EMSCRIPTEN_KEEPALIVE void drop(int id){ P.erase(id); G.erase(id); }
// out: 9 numbers of the homography, zoom, id of this alignment (drop it when done). Returns the matching points, 0 when nothing lines up. l,t,r,b = artwork box.
EMSCRIPTEN_KEEPALIVE int reg(int photo,int ref,double ratio,double l,double t,double r,double b,double*out){
  Pic&p=P[photo],&q=P[ref]; if(p.k.size()<8||q.k.size()<8) return 0; bool bin=p.d.type()==CV_8U;
  vector<vector<DMatch>> m; BFMatcher(bin?NORM_HAMMING:NORM_L2).knnMatch(q.d,p.d,m,2); vector<Point2f> s,d;
  for(auto&x:m) if(x.size()==2&&x[0].distance<ratio*x[1].distance){ s.push_back(p.k[x[0].trainIdx].pt); d.push_back(q.k[x[0].queryIdx].pt); }
  if(s.size()<8) return 0; Mat ok,M=findHomography(s,d,USAC_MAGSAC,4.0,ok,5000,.999); if(M.empty()) return 0;
  Rect A=box(l,t,r,b); std::set<std::pair<int,int>> u; for(size_t i=0;i<s.size();i++) if(ok.at<uchar>((int)i)&&d[i].x>A.x&&d[i].x<A.x+A.width&&d[i].y>A.y&&d[i].y<A.y+A.height) u.insert({cvRound(s[i].x),cvRound(s[i].y)});
  int n=(int)u.size(); if(n<MIN_ART) return 0; if(std::abs(determinant(M))<1e-300) return 0;
  vector<Point2f> c; perspectiveTransform(card(),c,M.inv()); double area=contourArea(c); if(!isContourConvex(c)||area<8000||contourArea(c,true)<0) return 0;
  Reg g; g.photo=photo; flatten(p,M,n,area,g); G[nextId]=g; for(int i=0;i<9;i++) out[i]=M.at<double>(i/3,i%3); out[9]=g.zoom; out[10]=nextId++; return n; }
// another version's picture, or the photo, laid where T puts it (see onto in finder/vision.py; prepare.py works out T ahead of time)
EMSCRIPTEN_KEEPALIVE int moved(int ref,double*T){ Pic p; warpPerspective(P[ref].img,p.img,Mat(3,3,CV_64F,T),Size(W,H),INTER_LINEAR,BORDER_REPLICATE); P[nextId]=p; return nextId++; }
EMSCRIPTEN_KEEPALIVE int shifted(int reg,double*T,double*out){ Reg&g=G[reg]; Reg x; x.photo=g.photo; Mat t(3,3,CV_64F,T),s; flatten(P[g.photo],Mat(t*g.M),g.n,g.zoom*g.zoom*W*H,x); warpPerspective(g.seen,s,t,Size(W,H),INTER_NEAREST); x.seen=x.seen&(s>0); for(int i=0;i<9;i++) out[i]=x.M.at<double>(i/3,i%3); G[nextId]=x; return nextId++; }
// Shortlist: every ORB point of the photo votes for the pictures whose points are nearly as close as the nearest. des = total*32 bytes, own = picture of each. Fills best[25], score[25].
struct Six{ int n=0,lim=79,D[6],T[6]; };
// one block of pictures against one photo point; its own function so the browser can optimise it after a few calls
EMSCRIPTEN_KEEPALIVE void scan(const uint8_t*q,const uint8_t*des,int from,int to,Six*z){
  v128_t a=wasm_v128_load(q),b=wasm_v128_load(q+16); for(int j=from;j<to;j++){ const uint8_t*r=des+j*32; v128_t c=wasm_i8x16_add(wasm_i8x16_popcnt(wasm_v128_xor(a,wasm_v128_load(r))),wasm_i8x16_popcnt(wasm_v128_xor(b,wasm_v128_load(r+16))));
    c=wasm_u32x4_extadd_pairwise_u16x8(wasm_u16x8_extadd_pairwise_u8x16(c)); c=wasm_i32x4_add(c,wasm_i32x4_shuffle(c,c,2,3,0,1)); int d=wasm_i32x4_extract_lane(c,0)+wasm_i32x4_extract_lane(c,1); if(d>z->lim) continue;
    int k=z->n<6?z->n++:5; while(k>0&&z->D[k-1]>d){ z->D[k]=z->D[k-1]; z->T[k]=z->T[k-1]; k--; } z->D[k]=d; z->T[k]=j; if(z->n==6) z->lim=std::min(79,z->D[5]-1); } }
EMSCRIPTEN_KEEPALIVE int vote(int photo,uint8_t*des,int32_t*own,int total,int pics,int32_t*best,float*score){
  Pic&p=P[photo]; vector<float> v(pics,0.f); vector<Six> z(p.d.rows); void(*volatile f)(const uint8_t*,const uint8_t*,int,int,Six*)=scan; for(int o=0;o<total;o+=8192) for(int i=0;i<p.d.rows;i++) f(p.d.ptr(i),des,o,std::min(total,o+8192),&z[i]);
  for(auto&q:z){ std::set<int> near; for(int k=0;k<q.n;k++) if(q.D[k]<=1.2*q.D[0]+1) near.insert(own[q.T[k]]); for(int o:near) v[o]+=1.f/near.size(); }
  vector<int> o(pics); for(int i=0;i<pics;i++) o[i]=i; int n=std::min(25,pics); std::partial_sort(o.begin(),o.begin()+n,o.end(),[&](int x,int y){ return v[x]>v[y]; }); for(int i=0;i<n;i++){ best[i]=o[i]; score[i]=v[o[i]]; } return n; }
// slide the whole card into place, then estimate blur. out: homography, blur
EMSCRIPTEN_KEEPALIVE int refine(int reg,int ref,double*out){
  Reg&g=G[reg]; Pic&p=P[g.photo],&q=P[ref]; Size z(W/2,H/2);
  auto half=[&](const Mat&a){ Mat x,y; if(a.depth()!=CV_8U){ Mat c=max(min(a,255.),0.); vector<Mat> v; split(c,v); for(auto&e:v){ Mat f(e.size(),CV_8U); for(int i=0;i<e.rows;i++) for(int j=0;j<e.cols;j++) f.at<uchar>(i,j)=(uchar)e.at<float>(i,j); e=f; } merge(v,x);} else x=a; cvtColor(x,y,COLOR_BGR2GRAY); resize(y,y,z,0,0,INTER_AREA); GaussianBlur(y,y,Size(),1.5); return y; };
  auto fine=[&](const Mat&a){ Mat x,d,v; half(a).convertTo(x,CV_32F); GaussianBlur(x,d,Size(),6); d=x-d; GaussianBlur(d.mul(d),v,Size(),6); cv::sqrt(v,v); return Mat(d/(v+4)); };
  Mat m,rf=fine(q.img); resize(g.seen,m,z,0,0,INTER_NEAREST); Reg start=g; bool moved=false; double most=0; vector<Point2f> c,o=card(); Mat S=Mat::diag(Mat(Vec3d(2,2,1)));
  for(int way=0;way<2;way++){ Mat K=Mat::eye(3,3,CV_32F),k; try{ findTransformECC(way?rf:half(q.img),way?fine(start.flat):half(start.flat),K,MOTION_HOMOGRAPHY,TermCriteria(3,40,1e-5),m,1); }catch(const cv::Exception&){ continue; }
    K.convertTo(k,CV_64F); k=S*k*S.inv(); perspectiveTransform(o,c,k); double e=0; for(int i=0;i<4;i++) e=std::max(e,(double)std::max(std::abs(c[i].x-o[i].x),std::abs(c[i].y-o[i].y))); if(e>45) continue;
    Reg x; x.photo=start.photo; flatten(p,k.inv()*start.M,start.n,start.zoom*start.zoom*W*H,x); Mat on; resize(x.seen,on,z,0,0,INTER_NEAREST); double f=countNonZero(on)?cv::mean(fine(x.flat).mul(rf),on)[0]:-1; if(!moved||f>most+.01){ g=x; most=f; moved=true; } }
  // blur_of
  double best=1e9,bs=0; if(countNonZero(g.seen)<5000) bs=9; else { Mat u,a,r; g.flat.convertTo(u,CV_8U,1,-.5); cvtColor(u,a,COLOR_BGR2GRAY); a.convertTo(a,CV_32F); cvtColor(q.img,r,COLOR_BGR2GRAY); r.convertTo(r,CV_32F);
    for(double s:{.4,.8,1.2,1.7,2.3,3.,4.,5.5,7.5}){ Mat b; GaussianBlur(r,b,Size(),s); double n=0,sx=0,sy=0,xx=0,xy=0; for(int i=0;i<H;i++) for(int j=0;j<W;j++) if(g.seen.at<uchar>(i,j)){ double x=b.at<float>(i,j),y=a.at<float>(i,j); n++; sx+=x; sy+=y; xx+=x*x; xy+=x*y; }
      double k=(n*xy-sx*sy)/(n*xx-sx*sx),c=(sy-k*sx)/n,e=0; for(int i=0;i<H;i++) for(int j=0;j<W;j++) if(g.seen.at<uchar>(i,j)) e+=std::abs(k*b.at<float>(i,j)+c-a.at<float>(i,j)); e/=n; if(e<best){ best=e; bs=s; } } }
  for(int i=0;i<9;i++) out[i]=g.M.at<double>(i/3,i%3); out[9]=bs; return moved; }
}
// ---- what the flattened photo shows. Each function below is the one of the same name in finder/vision.py ----
#define EACH for(int i=0;i<H;i++) for(int j=0;j<W;j++)
typedef Mat_<Vec3f> M3; typedef Mat_<float> M1; typedef Mat_<uchar> MB;
template<class T> static double median(vector<T>&v){ if(v.empty()) return 0; size_t h=v.size()/2; std::nth_element(v.begin(),v.begin()+h,v.end()); double a=v[h]; return v.size()%2?a:(a+*std::max_element(v.begin(),v.begin()+h))/2; }
static double quantile(vector<float> v,double p){ std::sort(v.begin(),v.end()); double x=p*(v.size()-1); size_t i=(size_t)x; return i+1<v.size()?v[i]+(x-i)*(v[i+1]-v[i]):v[i]; }
static M3 soft(int id,double blur){ Mat a; GaussianBlur(P[id].img,a,Size(),std::max(blur,.4)); a.convertTo(a,CV_32F); return a; }
static M1 top(const M3&a){ M1 o(a.size()); for(int i=0;i<a.rows;i++) for(int j=0;j<a.cols;j++){ auto&v=a(i,j); o(i,j)=std::max({v[0],v[1],v[2]}); } return o; }
static M1 low(const M3&a){ M1 o(a.size()); for(int i=0;i<a.rows;i++) for(int j=0;j<a.cols;j++){ auto&v=a(i,j); o(i,j)=std::min({v[0],v[1],v[2]}); } return o; }
static M1 grey(const M3&a){ M1 o(a.size()); for(int i=0;i<a.rows;i++) for(int j=0;j<a.cols;j++){ auto&v=a(i,j); o(i,j)=(v[0]+v[1]+v[2])/3; } return o; }
static M3 real(const Mat&a){ Mat o; a.convertTo(o,CV_32F); return o; }
static Mat gauss(const Mat&a,double s){ Mat o; GaussianBlur(a,o,Size(),s); return o; }
static M3 gap(const Mat&a,const Mat&b){ Mat o; absdiff(a,b,o); return o; }
// one region: left, top, right, bottom, kind (0 box, 1 border band, 2 whole back)
static MB area(const double*z){ MB m=MB::zeros(H,W); if(z[4]==1){ int a=int(RIM*W),e=int(.012*W); m(Rect(e,e,W-2*e,a-e))=255; m(Rect(e,H-a,W-2*e,a-e))=255; m(Rect(e,a,a-e,H-2*a))=255; m(Rect(W-a,a,a-e,H-2*a))=255; } else m(box(z[0],z[1],z[2],z[3]))=255; return m; }
// _light: fits ref*(a+bx+cy)+d per colour where "use" is true, and relights any picture with it
struct Light{ double C[3][4]; Light(const M3&q,const M3&ref,const MB&use){
    vector<Point> all,s; EACH if(use(i,j)){ auto&v=q(i,j); if(std::max({v[0],v[1],v[2]})<250) all.push_back({j,i}); } size_t k=std::max<size_t>(1,all.size()/6000); for(size_t i=0;i<all.size();i+=k) s.push_back(all[i]); int n=(int)s.size();
    for(int c=0;c<3;c++){ vector<double> w(n,1); Mat co; for(int it=0;it<4;it++){ Matx44d A=Matx44d::zeros(); Vec4d B(0,0,0,0);
      for(int i=0;i<n;i++){ double r=ref(s[i])[c],t=q(s[i])[c],ww=w[i]*w[i]; Vec4d a(r,r*(s[i].x/(double)W-.5),r*(s[i].y/(double)H-.5),40); for(int x=0;x<4;x++){ B[x]+=ww*a[x]*t; for(int y=0;y<4;y++) A(x,y)+=ww*a[x]*a[y]; } }
      solve(Mat(A),Mat(B),co,DECOMP_SVD); for(int x=0;x<4;x++) C[c][x]=co.at<double>(x); for(int i=0;i<n;i++){ double e=(at(ref(s[i])[c],c,s[i].y,s[i].x)-q(s[i])[c])/12; w[i]=std::sqrt(1/(1+e*e)); } } } }
  double at(double v,int c,int i,int j)const{ return v*(C[c][0]+C[c][1]*(j/(double)W-.5)+C[c][2]*(i/(double)H-.5))+40*C[c][3]; }
  M3 operator()(const M3&a)const{ M3 o(H,W); EACH for(int c=0;c<3;c++) o(i,j)[c]=(float)std::min(255.,std::max(0.,at(a(i,j)[c],c,i,j))); return o; } };
struct Held{ MB other,cover,seen; }; static std::map<int,Held> HELD;
extern "C" {
EMSCRIPTEN_KEEPALIVE void hide_glare(int reg,int*refs,int n,double blur){
  Reg&g=G[reg]; M1 most=M1::zeros(H,W),first; for(int r=0;r<n;r++){ M3 a=soft(refs[r],blur); if(!r) first=low(a); most=cv::max(most,top(a)); }
  MB dark=(most<120)&g.seen; if(countNonZero(dark)<300) return; M1 lo=low(g.flat),haze=M1::zeros(H,W),w=M1::zeros(H,W); EACH if(dark(i,j)){ haze(i,j)=lo(i,j)-first(i,j); w(i,j)=1; }
  M1 a=gauss(haze,22),b=gauss(w,22); EACH if(a(i,j)/(b(i,j)+1e-4)>55) g.seen.at<uchar>(i,j)=0; }
// z: n regions of 6 numbers, the last is 1 to leave it out. out: per region vote (0 no difference, 1 a, 2 b, 3 neither, 4 unclear, 5 not visible) and t (0 = a, 1 = b)
EMSCRIPTEN_KEEPALIVE void compare(int reg,int a,int b,double blur,double*z,int n,double*out){
  Reg&g=G[reg]; M3 f=g.flat,A=soft(a,blur),B=soft(b,blur),LA=A,LB=B; M1 diff=top(gap(A,B)),sharp=top(gap(real(P[a].img),real(P[b].img))); MB same=(diff<6)&g.seen; bool lit=countNonZero(same&(top(f)<250))>4000; double noise=12;
  if(lit){ Light L(f,A,same); LA=L(A); LB=L(B); vector<float> v; EACH if(same(i,j)) for(int c=0;c<3;c++) v.push_back(std::abs(f(i,j)[c]-LA(i,j)[c])); noise=median(v); }
  for(int k=0;k<n;k++,z+=6,out+=2){ out[0]=out[1]=0; if(z[5]) continue; MB px=area(z); int size=countNonZero(px); if(countNonZero(px&(sharp>40))<60) continue; if(countNonZero(px&g.seen)<(z[4]==1?.45:.8)*size){ out[0]=5; continue; }
    vector<Point> act; double md=0; EACH if(px(i,j)&&g.seen.at<uchar>(i,j)&&diff(i,j)>18){ act.push_back({j,i}); md+=diff(i,j); } if(act.size()<40||md/act.size()<14+2.5*noise){ out[0]=4; continue; }
    double best=1e18,ea=0,eb=0,T=0,dn=0,off=0,m=act.size()*3.; int step=z[4]==2?3:1; double vv=0,av=0; for(auto&q:act) for(int c=0;c<3;c++){ double v=LB(q)[c]-LA(q)[c]; vv+=v*v; av+=std::abs(v); }
    for(int dy=-3;dy<=3;dy+=step) for(int dx=-3;dx<=3;dx+=step){ double x=0,y=0,dv=0,sa[3]={0,0,0},sb[3]={0,0,0}; for(auto&q:act){ int i=q.y-dy,j=q.x-dx; Vec3f p=(i>=0&&i<H&&j>=0&&j<W)?f(i,j):Vec3f(0,0,0); auto&u=LA(q),&w=LB(q); for(int c=0;c<3;c++){ double da=p[c]-u[c],db=p[c]-w[c]; x+=std::abs(da); y+=std::abs(db); dv+=da*(w[c]-u[c]); sa[c]+=da; sb[c]+=db; } }
      if(std::min(x,y)/m<best){ best=std::min(x,y)/m; ea=x/m; eb=y/m; T=dv/vv; dn=av/m; double*s=x<y?sa:sb; off=std::max({std::abs(s[0]),std::abs(s[1]),std::abs(s[2])})/act.size(); } }
    out[0]=T<.33&&ea<.6*dn?1:T>.67&&eb<.6*dn?2:std::min(ea,eb)>.75*dn?3:4; if(z[4]>0&&lit&&off>40) out[0]=3; out[1]=T; } }
EMSCRIPTEN_KEEPALIVE double likeness(int reg,int ref,double blur){
  Reg&g=G[reg]; auto d=[&](const Mat&im){ M1 x=gauss(grey(im),std::max(blur,1.2)); return M1(x-gauss(x,12)); }; M1 x=d(g.flat),y=d(real(P[ref].img)); double xy=0,xx=0,yy=0; EACH if(g.seen.at<uchar>(i,j)){ double a=x(i,j),b=y(i,j); xy+=a*b; xx+=a*a; yy+=b*b; } return xy/(std::sqrt(xx*yy)+1e-6); }
}
static bool comes_from_outside(const Pic&p,const Mat&M,const MB&part,double light){
  const int z=24; Mat to=Mat(Matx33d(.5,0,z,0,.5,z,0,0,1))*M,a8,s8; Size S(part.cols+2*z,part.rows+2*z); warpPerspective(p.img,a8,to,S,INTER_AREA); a8=gauss(a8,1.5); warpPerspective(Mat(p.img.size(),CV_8U,Scalar(255)),s8,to,S,INTER_NEAREST); M3 im=real(a8); MB on=s8>0;
  for(int turn=0;turn<4;turn++){ MB a=part,o=on; M3 i=im; if(turn){ int how[]={0,ROTATE_90_COUNTERCLOCKWISE,ROTATE_180,ROTATE_90_CLOCKWISE}; Mat x,y,v; rotate(part,x,how[turn]); rotate(im,y,how[turn]); rotate(on,v,how[turn]); a=x; i=y; o=v; }       // each edge in turn is the left one
    int first=0; while(first<a.cols&&!countNonZero(a.col(first))) first++; if(first>36||first>=a.cols) continue; vector<int> all,at,rows; for(int y=0;y<a.rows;y++) if(countNonZero(a(Range(y,y+1),Range(first,std::min(first+8,a.cols))))) all.push_back(y+z); int q=(int)all.size()/4; at.assign(all.begin()+q,all.end()-q); if(at.size()<4) continue;
    auto tone=[&](const vector<int>&r,int c0,int c1){ Vec3d t; for(int c=0;c<3;c++){ vector<float> v; for(int y:r) for(int x=c0;x<c1;x++) v.push_back(i(y,x)[c]); t[c]=median(v); } return t; }; auto like=[&](const Vec3d&x,const Vec3d&y){ return norm(x-y)<30*light; };
    double seen=0; for(int y:at) for(int x=z-16;x<z-5;x++) seen+=o(y,x)>0; if(seen/(at.size()*11.)<.9) continue; int wide=at.back()-at[0]+24; for(int y=z;y<std::max(at[0]-wide,z);y++) rows.push_back(y); for(int y=std::min(at.back()+wide,a.rows+z);y<a.rows+z;y++) rows.push_back(y); if(rows.size()<=20) continue;
    Vec3d skin=tone(at,z+first+2,z+first+12),beside=tone(at,z-16,z-5); bool ok=like(skin,beside)&&!like(beside,tone(rows,z-16,z-5)); for(int x=z+2;ok&&x<z+first;x+=6) ok=like(skin,tone(at,x,x+6)); if(ok) return true; }
  return false; }
extern "C" {
// What held_against saw, at half size: where the photo shows something else, which of that is a finger or shine, and where there was something to compare. Kept under an id of its own (let_go when done)
EMSCRIPTEN_KEEPALIVE void let_go(int id){ HELD.erase(id); }
// l,t,r,b = a part to leave out, all 0 for none. out: largest part that looks like print, unseen share, largest that looks like a cover, share of the front covered. Returns the id
EMSCRIPTEN_KEEPALIVE int held_against(int reg,int ref,double l,double t,double r_,double b,double*out){
  Reg&g=G[reg]; const int w=W/2,h=H/2,Z=(int)WINDOW; Size hs(w,h); int id=nextId++; Held&K=HELD[id]; K.other=MB::zeros(h,w); K.cover=MB::zeros(h,w); auto bx=[](const Mat&a,int z){ Mat o; boxFilter(a,o,-1,Size(z,z)); return o; }; auto tiny=[&](const Mat&a){ Mat o; resize(a,o,hs,0,0,INTER_AREA); return real(o); };
  #define HALF for(int i=0;i<h;i++) for(int j=0;j<w;j++)
  Mat s; warpPerspective(Mat(P[g.photo].img.size(),CV_8U,Scalar(255)),s,g.M,Size(W,H),INTER_NEAREST); resize(s,s,hs,0,0,INTER_NEAREST); MB on=s>0; M1 o; on.convertTo(o,CV_32F,1/255.); M1 n=M1(bx(o,Z)+1e-6);
  int k=int(RIM*W*.25)+2; MB in=MB::zeros(h,w); in(Rect(k,k,w-2*k,h-2*k))=255; double whole=countNonZero(in); in=in&on&(n>.6); K.seen=in; out[0]=out[2]=out[3]=0; out[1]=1; if(countNonZero(in)<1250) return id;
  M3 q=tiny(g.flat),R; M1 gq=grey(q),x=gq-M1(bx(gq,Z)),xx=bx(x.mul(x),Z); double best=0,bs=0; bool any=false;
  for(double sg:{.4,1.2,2.3,4.,5.5,7.5}){ M3 r=tiny(gauss(P[ref].img,sg)); M1 a=grey(r),y=a-M1(bx(a,Z)),yy=bx(y.mul(y),Z),xy=bx(x.mul(y),Z); vector<float> v; HALF if(in(i,j)&&yy(i,j)>25) v.push_back(xy(i,j)/(std::sqrt(std::max(xx(i,j),0.f)*yy(i,j))+1)); double fit=median(v); if(!any||fit>best+.002){ best=fit; R=r; bs=sg; any=true; } }
  q=gauss(q,.6); R=gauss(R,.6); M1 ql=low(q),rl=low(R); MB use=in&(ql<232)&(rl>25); if(countNonZero(use)<=500) use=in; M1 mg=grey(q),mr0=grey(R); vector<float> ra,rc[3]; HALF if(use(i,j)){ float a=mg(i,j)/(mr0(i,j)+1e-3f); ra.push_back(a); for(int c=0;c<3;c++) rc[c].push_back(q(i,j)[c]/(R(i,j)[c]+1e-3f)/(a+1e-3f)); }
  double bright=quantile(ra,.75),light=std::max(median(ra),.05); bright=std::max(light,bright); Vec3f col(median(rc[0]),median(rc[1]),median(rc[2])); HALF for(int c=0;c<3;c++) R(i,j)[c]*=col[c];
  Mat o3,n3; merge(vector<Mat>{o,o,o},o3); merge(vector<Mat>{n,n,n},n3); auto avg=[&](const Mat&a){ Mat d; divide(bx(a.mul(o3),Z),n3,d); return M3(d); };
  M3 mq=avg(q),q2=avg(q.mul(q)); M1 vq(h,w),ms=grey(mq),off(h,w,1e9f),tint(h,w,1e9f); HALF{ float v=0; for(int c=0;c<3;c++) v+=std::max(q2(i,j)[c]-mq(i,j)[c]*mq(i,j)[c],0.f); vq(i,j)=v/3; }
  static const int go[13][2]={{0,0},{1,0},{-1,0},{0,1},{0,-1},{-2,-2},{-2,0},{-2,2},{0,-2},{0,2},{2,-2},{2,0},{2,2}};
  for(auto&d:go){ M3 T(h,w); HALF T(i,j)=R((i-d[1]+h)%h,(j-d[0]+w)%w); M3 mr=avg(T),r2=avg(T.mul(T)),qr=avg(q.mul(T)); HALF{ auto&A=mq(i,j),&B=mr(i,j); double rs=(B[0]+B[1]+B[2])/3.,m=ms(i,j),vr=0,cv=0,ab=0,bb=0; for(int c=0;c<3;c++){ vr+=std::max((double)r2(i,j)[c]-(double)B[c]*B[c],0.); cv+=qr(i,j)[c]-(double)A[c]*B[c]; ab+=(double)A[c]*B[c]; bb+=(double)B[c]*B[c]; } vr/=3; cv/=3; ab/=3; bb/=3;
      double mean=(m+4)/(rs+4),a=std::min(1.3*mean,std::max(.3*mean,(cv+ab-m*rs+30*mean)/(vr+bb-rs*rs+30))),e[3],em=0,dd=0; for(int c=0;c<3;c++){ e[c]=A[c]-a*B[c]; em+=e[c]/3; } for(int c=0;c<3;c++){ double f=std::max(std::abs(e[c]-em)-14*light,0.); dd+=f*f/3; } off(i,j)=std::min(off(i,j),(float)(std::max(vq(i,j)-2*a*cv+a*a*vr,0.)+dd));
      double pq=0,pp=0,tt=0; for(int c=0;c<3;c++){ pq+=(A[c]-m)*(B[c]-rs); pp+=(B[c]-rs)*(B[c]-rs); } a=std::min(1.3*mean,std::max(.3*mean,pq/(pp+30))); for(int c=0;c<3;c++){ double f=(A[c]-m)-a*(B[c]-rs); tt+=f*f; } tint(i,j)=std::min(tint(i,j),(float)std::sqrt(tt)); } }
  M1 rm=grey(R),wide=bx(top(q)-low(q),Z),lo,rb=bx(rm,Z); ql=low(q); rl=low(R); lo=bx(ql,Z); MB g1=MB::zeros(h,w),g2=MB::zeros(h,w),skip=MB::zeros(h,w); HALF{ auto&A=mq(i,j); double m=ms(i,j),va=0; for(int c=0;c<3;c++) va+=(A[c]-m)*(A[c]-m)/3; g1(i,j)=ql(i,j)>232&&rl(i,j)*bright<215?255:0; g2(i,j)=vq(i,j)+va<80&&wide(i,j)<22&&lo(i,j)>120&&lo(i,j)>1.25*bright*rb(i,j)?255:0; }
  dilate(g1,g1,Mat::ones(Z,Z,CV_8U)); dilate(g2,g2,Mat::ones(Z+4,Z+4,CV_8U)); in=in&~(g1|g2); if(r_>l){ double z[5]={l,t,r_,b,0}; MB f=area(z); HALF skip(i,j)=f(2*i,2*j); dilate(skip,skip,Mat::ones(Z,Z,CV_8U)); }
  MB ot=MB::zeros(h,w); double limit=bs<3?20:12; HALF ot(i,j)=(std::sqrt(off(i,j))>limit*light||(i>=28&&i<h-28&&j>=28&&j<w-28&&tint(i,j)>TINT*light))&&in(i,j)&&!skip(i,j)?255:0; morphologyEx(ot,ot,MORPH_OPEN,Mat::ones(Z+2,Z+2,CV_8U)); auto spread=[&](const M1&a){ M1 m=bx(a,2*Z-7); Mat v=cv::max(Mat(bx(a.mul(a),2*Z-7)-m.mul(m)),0.); cv::sqrt(v,v); return M1(v); }; M1 sr=spread(rm),sq=spread(gq); MB clear=in.clone(); HALF if(sr(i,j)>9&&sq(i,j)<=.25f*sr(i,j)&&!ot(i,j)) clear(i,j)=0;
  Mat la,st,ce,near; int m=connectedComponentsWithStats(ot,la,st,ce),big[2]={0,0}; M1 b5=bx(gq,5),ro=cv::max(Mat(bx(gq.mul(gq),5)-b5.mul(b5)),0.),lift(h,w),rest(h,w); cv::sqrt(ro,ro); { Mat d; dilate(ot,d,Mat::ones(25,25,CV_8U)); connectedComponents(d,near); }
  HALF{ double og=0,gg=0,e=0; for(int c=0;c<3;c++){ double G_=255-R(i,j)[c]*bright,O=q(i,j)[c]-R(i,j)[c]*bright; og+=O*G_; gg+=G_*G_; } double a=std::min(1.,std::max(0.,og/(gg+1))); for(int c=0;c<3;c++) e+=std::abs(q(i,j)[c]-R(i,j)[c]*bright-a*(255-R(i,j)[c]*bright))/3; lift(i,j)=a; rest(i,j)=e; }
  vector<double> bare(m); vector<int> group(m); vector<char> cover(m,0); std::set<int> beside;
  for(int n_=1;n_<m;n_++){ MB all=la==n_,part; erode(all,part,Mat::ones(5,5,CV_8U)); if(!countNonZero(part)) part=all; vector<float> a,b_,c; HALF if(part(i,j)){ if(a.empty()) group[n_]=near.at<int>(i,j); a.push_back(ro(i,j)); b_.push_back(lift(i,j)); c.push_back(rest(i,j)); } bare[n_]=median(a)/light;
    if(bare[n_]<5&&comes_from_outside(P[g.photo],g.M,all,light)){ cover[n_]=1; beside.insert(group[n_]); } if(quantile(b_,.1)>.05&&quantile(c,.75)<9*light) cover[n_]=1; }       // every colour moved the same way towards white
  for(int n_=1;n_<m;n_++){ if(beside.count(group[n_])&&bare[n_]<10) cover[n_]=1; int&x=big[(int)cover[n_]]; x=std::max(x,st.at<int>(n_,CC_STAT_AREA)); } HALF if(cover[la.at<int>(i,j)]) K.cover(i,j)=255;       // the nail, or a tip that the middle of the finger doesn't join
  double sum=std::max(1.,(double)countNonZero(in)); out[0]=big[0]/sum; out[1]=1-countNonZero(clear)/whole; out[2]=big[1]/sum; out[3]=countNonZero(K.cover)/(double)(w*h); K.other=ot; K.seen=clear; return id; }
EMSCRIPTEN_KEEPALIVE double foil_against(int reg,int ref){
  Reg&g=G[reg]; int k=int(RIM*W*.5); Mat s; warpPerspective(Mat(P[g.photo].img.size(),CV_8U,Scalar(255)),s,g.M,Size(W,H),INTER_NEAREST); M1 on; Mat(s>0).convertTo(on,CV_32F,1/255.);
  auto bx=[&](const Mat&a){ Mat o; boxFilter(a,o,-1,Size(31,31)); return M1(o); }; M1 n=M1(bx(on)+1e-6); auto spread=[&](const M1&a,M1&m,M1&d){ divide(bx(a.mul(on)),n,m); Mat q; divide(bx(a.mul(a).mul(on)),n,q); q=cv::max(Mat(q-m.mul(m)),0.); cv::sqrt(q,d); };
  MB in=MB::zeros(H,W); in(Rect(k,k,W-2*k,H-2*k))=255; in=in&(on>0)&(n>.6); double inside=countNonZero(in); if(inside<5000) return 0;
  M1 q=gauss(grey(g.flat),1.2),r0=grey(real(P[ref].img)),mq,sq,C,SR; spread(q,mq,sq); double best=0; bool any=false;
  for(double b:{.4,.8,1.2,1.7,2.3,3.,4.,5.5,7.5}){ M1 r=gauss(r0,std::hypot(b,1.2)),mr,sr,c; spread(r,mr,sr); Mat t; divide(bx(q.mul(r).mul(on)),n,t); divide(Mat(t-mq.mul(mr)),Mat(sq.mul(sr)+1e-3),c); vector<float> v; EACH if(in(i,j)&&sr(i,j)>5) v.push_back(c(i,j));
    double fit=v.size()>2000?median(v):0; if(!any||fit>best+.002){ best=fit; C=c; SR=sr; any=true; } }
  MB blank=MB::zeros(H,W),other=MB::zeros(H,W),near; EACH if(in(i,j)){ blank(i,j)=SR(i,j)>9&&sq(i,j)<=.25f*SR(i,j)?255:0; other(i,j)=sq(i,j)>7&&C(i,j)<.5f?255:0; } dilate(blank,near,Mat::ones(31,31,CV_8U)); other=other&~near; morphologyEx(other,other,MORPH_OPEN,Mat::ones(41,41,CV_8U));
  Mat l,st,ce; int m=connectedComponentsWithStats(other,l,st,ce),big=0; for(int i=1;i<m;i++) big=std::max(big,st.at<int>(i,CC_STAT_AREA)); return big/inside; }
// print_apart, with _detail_match. 0 = None, 1 = a, 2 = b
struct Fine{ M1 best,s; };
static Fine detail_match(const M3&q_,const M3&r_){
  Size hs(W/2,H/2); auto bx=[](const Mat&a){ Mat o; boxFilter(a,o,-1,Size(15,15)); return M1(o); }; auto even=[&](const M3&x){ Mat a; resize(grey(x),a,hs,0,0,INTER_AREA); M1 d=gauss(a,.8)-gauss(a,9),v=gauss(d.mul(d),12),o; cv::sqrt(v,v); divide(d,Mat(v+6),o); return o; };
  auto spread=[&](const M1&a,M1&m,M1&s){ m=bx(a); s=M1(cv::max(Mat(bx(a.mul(a))-m.mul(m)),1e-6)); cv::sqrt(s,s); }; M1 q=even(q_),r=even(r_),mq,sq,mr,sr; spread(q,mq,sq); spread(r,mr,sr); int h=q.rows,w=q.cols; Fine f{M1(h,w,-1.f),sr};
  for(int dx=-2;dx<3;dx++) for(int dy=-2;dy<3;dy++){ M1 t(h,w),mt,st; for(int i=0;i<h;i++) for(int j=0;j<w;j++) t(i,j)=r((i-dy+h)%h,(j-dx+w)%w); spread(t,mt,st); M1 x=bx(q.mul(t)); for(int i=0;i<h;i++) for(int j=0;j<w;j++) f.best(i,j)=std::max(f.best(i,j),std::abs((x(i,j)-mq(i,j)*mt(i,j))/(sq(i,j)*st(i,j)+.05f))); } return f; }
EMSCRIPTEN_KEEPALIVE int print_apart(int reg,int a,int b){
  Reg&g=G[reg]; M3 A=real(P[a].img),B=real(P[b].img); Fine fa=detail_match(g.flat,A),fb=detail_match(g.flat,B),same=detail_match(A,B); const int h=H/2,w=W/2; Mat on; resize(g.seen,on,Size(w,h),0,0,INTER_NEAREST); int found=0;
  for(int who=1;who<3;who++){ Fine&mine=who==1?fa:fb,&other=who==1?fb:fa; Mat pale; resize(low(who==1?B:A),pale,Size(w,h),0,0,INTER_NEAREST); MB m=MB::zeros(h,w); for(int i=14;i<h-14;i++) for(int j=14;j<w-14;j++) m(i,j)=on.at<uchar>(i,j)&&same.best(i,j)<.35&&mine.s(i,j)>.35&&mine.best(i,j)>.6&&other.best(i,j)<.35?255:0;
    morphologyEx(m,m,MORPH_OPEN,Mat::ones(7,7,CV_8U)); Mat la,st,ce; int n=connectedComponentsWithStats(m,la,st,ce); for(int k=1;k<n;k++){ if(st.at<int>(k,CC_STAT_AREA)<PRINT*h*w) continue; vector<float> x,y; double p=0; for(int i=0;i<h;i++) for(int j=0;j<w;j++) if(la.at<int>(i,j)==k){ x.push_back(mine.best(i,j)); y.push_back(other.best(i,j)); p+=pale.at<float>(i,j)>150; }
      if(median(x)>.8&&median(y)<.3&&p/x.size()<.05) found|=who; } }
  return found==3?0:found; }
// The engine's _details. held: n ids; apart: n by n, 1 where two photos are from different angles; least: smallest share that counts.
// out: how many parts no other photo clears, how many covers one does, how many parts that look like print one does, then the middle of each as shares of the front, largest first
EMSCRIPTEN_KEEPALIVE void details(int*held,int*apart,int n,double least,double*out,int room){
  MB set[3]; for(int v=0;v<n;v++){ MB&mask=HELD[held[v]].other,clear=MB::zeros(mask.size()); for(int w=0;w<n;w++) if(apart[v*n+w]){ MB o; dilate(HELD[held[w]].other,o,Mat::ones((int)WINDOW,(int)WINDOW,CV_8U)); clear=clear|(HELD[held[w]].seen&~o); }
    Mat lab; int m=connectedComponents(mask,lab); for(int i=1;i<m;i++){ MB part=lab==i; double a=countNonZero(part); if(a/mask.total()<least) continue; MB&to=set[countNonZero(clear&part)/a<=.8?0:countNonZero(HELD[held[v]].cover&part)==a?1:2]; to=to.empty()?part:MB(to|part); } }
  double*p=out+3; for(int s=0;s<3;s++){ out[s]=0; if(set[s].empty()) continue; Mat l,st,ce; int m=connectedComponentsWithStats(set[s],l,st,ce); vector<int> o; for(int i=1;i<m;i++) o.push_back(i); std::stable_sort(o.begin(),o.end(),[&](int a,int b){ return st.at<int>(a,CC_STAT_AREA)>st.at<int>(b,CC_STAT_AREA); }); for(int i:o) if(out[s]<room){ *p++=ce.at<double>(i,0)/set[s].cols; *p++=ce.at<double>(i,1)/set[s].rows; out[s]++; } } }
// _strange and unexplained in one. l,t,r,b = a part to leave out, all 0 for none. out: the middle of each patch as shares of the front. Returns how many patches, -1 when too little is visible
EMSCRIPTEN_KEEPALIVE int strange(int reg,int ref,double blur,double l,double t,double r,double b,double*out,int room){
  Reg&g=G[reg]; M3 f=g.flat,A=soft(ref,blur); M1 hi=top(f); if(countNonZero(g.seen&(hi<250))<4000) return -1; M3 L=Light(f,A,g.seen)(A),d=f-L; M1 e(H,W); int k=int(RIM*W*.5);
  EACH{ auto&v=d(i,j); bool no=!g.seen.at<uchar>(i,j)||(std::min({v[0],v[1],v[2]})>12&&hi(i,j)>200)||i<k||i>=H-k||j<k||j>=W-k; e(i,j)=no?0:std::max({std::abs(v[0]),std::abs(v[1]),std::abs(v[2])}); } if(r>l) e(box(l,t,r,b))=0;
  cv::blur(e,e,Size(15,15)); MB bad=e>38; Mat la,st,ce; int m=connectedComponentsWithStats(bad,la,st,ce),c=0; for(int i=1;i<m&&c<room;i++) if(st.at<int>(i,CC_STAT_AREA)>.004*W*H){ out[2*c]=ce.at<double>(i,0)/W; out[2*c+1]=ce.at<double>(i,1)/H; c++; } return c; }
// z as in compare. out: per region state (1 ok, 2 hidden, 3 faint, 4 differs, 5 extra) and r
EMSCRIPTEN_KEEPALIVE void check_regions(int reg,int ref,double blur,double*z,int n,double*out){
  Reg&g=G[reg]; M3 f=g.flat,A=soft(ref,blur); MB use=g.seen&(top(f)<250); bool can=countNonZero(use)>=4000; M1 L,Q,raw=grey(real(P[ref].img)); double noise=0; if(can){ L=grey(Light(f,A,use)(A)); Q=grey(f); vector<float> v; EACH{ if(!g.seen.at<uchar>(i,j)) Q(i,j)=L(i,j); if(use(i,j)) v.push_back(std::abs(Q(i,j)-L(i,j))); } noise=median(v); }
  for(int k=0;k<n;k++,z+=6,out+=2){ out[0]=0; out[1]=1; if(z[5]) continue; out[0]=2; if(!can) continue; Rect R=box(z[0],z[1],z[2],z[3]); if(countNonZero(g.seen(R))<.97*R.area()) continue;
    M1 a=L(R).clone(),q,o=raw(R).clone(); auto mid=[](const M1&m){ vector<float> v(m.begin(),m.end()); return median(v); }; double a0=mid(a),best=1e18; MB ink=MB(abs(a-a0)>14),near; for(int dy=-3;dy<=3;dy++) for(int dx=-3;dx<=3;dx++){ Rect S=R+Point(dx,dy); if((S&Rect(0,0,W,H))!=S) continue; double e=norm(Q(S),a,NORM_L1)/R.area(); if(e<best){ best=e; q=Q(S).clone(); } }
    dilate(ink,near,Mat::ones(5,5,CV_8U)); M1 d=q-a,bl=M1::zeros(d.size()); vector<float> v,u; for(int i=0;i<d.rows;i++) for(int j=0;j<d.cols;j++) if(!near(i,j)){ v.push_back(d(i,j)); u.push_back(q(i,j)); } bool room=v.size()>50; double lift=room?median(v):0,paper=room?median(u):mid(q); for(int i=0;i<d.rows;i++) for(int j=0;j<d.cols;j++) if(!near(i,j)) bl(i,j)=d(i,j)-lift;
    cv::blur(bl,bl,Size(7,7)); double blob=norm(bl,NORM_INF),r=1,gain=1; if(countNonZero(abs(o-mid(o))>40)>60){ double s=0,c=0; for(int i=0;i<a.rows;i++) for(int j=0;j<a.cols;j++) if(ink(i,j)){ s+=std::abs(a(i,j)-a0); c++; } if(c<40||s/c<12+2*noise){ out[0]=3; continue; }
      double xy=0,xx=0,yy=0; for(int i=0;i<a.rows;i++) for(int j=0;j<a.cols;j++) if(near(i,j)){ double x=a(i,j)-a0,y=q(i,j)-paper; xy+=x*y; xx+=x*x; yy+=y*y; } r=xy/(std::sqrt(xx*yy)+1e-6); gain=xy/xx; }
    out[0]=r<.8||gain<.5?4:blob>22+2*noise?5:std::abs(lift)>14?2:1; out[1]=r; } }
// out: how much of the border is in view, and how far its colour is from this picture's (-1 when it can't be judged): border_seen and border_off
EMSCRIPTEN_KEEPALIVE void border(int reg,int ref,double blur,double*z,double*out){
  Reg&g=G[reg]; M3 f=g.flat,A=soft(ref,blur); MB px=area(z),ok=g.seen&(top(f)<250),wide,rim=ok&px,rest; double size=countNonZero(px); out[0]=countNonZero(px&g.seen)/size; out[1]=-1; dilate(px,wide,Mat::ones(9,9,CV_8U)); rest=ok&~wide; if(countNonZero(rest)<4000||countNonZero(rim)<.45*size) return;
  M3 L=Light(f,A,rest)(A); for(int c=0;c<3;c++){ vector<float> v; EACH if(rim(i,j)) v.push_back(f(i,j)[c]-L(i,j)[c]); out[1]=std::max(out[1],std::abs(median(v))); } }
// one edge of cut_shift. strip runs from outside the card inwards, left to right
static int edge(const M3&s,const MB&vis,int margin){
  int n=margin*2,first=-1; for(int j=0;j<n&&first<0;j++) if(countNonZero(vis.col(j))>.8*vis.rows) first=j; if(first<0||first>margin*.7) return -9999; double bg[3]; for(int c=0;c<3;c++){ vector<float> v; for(int i=0;i<s.rows;i++) for(int j=first;j<first+8;j++) v.push_back(s(i,j)[c]); bg[c]=median(v); }
  int run=0; vector<char> on(n); for(int j=0;j<n;j++){ vector<float> v; for(int i=0;i<s.rows;i++){ auto&p=s(i,j); v.push_back((float)std::sqrt((p[0]-bg[0])*(p[0]-bg[0])+(p[1]-bg[1])*(p[1]-bg[1])+(p[2]-bg[2])*(p[2]-bg[2]))); } on[j]=median(v)>20; } for(int j=first+4;j<n;j++){ run=on[j]?run+1:0; if(run==6) return j-5-margin; } return -9999; }
// out: shift across and down as shares of the card, 9 = not known
EMSCRIPTEN_KEEPALIVE void cut_shift(int reg,double*out){
  Reg&g=G[reg]; int mx=int(.22*W),my=int(.22*H); Mat M=Mat(Matx33d(1,0,mx,0,1,my,0,0,1))*g.M,a,s; Size S(W+2*mx,H+2*my); warpPerspective(P[g.photo].img,a,M,S); a=gauss(a,2); cvtColor(a,a,COLOR_BGR2Lab); a.convertTo(a,CV_32F); warpPerspective(Mat(P[g.photo].img.size(),CV_8U,Scalar(255)),s,M,S,INTER_NEAREST); s=s>0;
  Range ys(my+H/5,my+4*H/5),xs(mx+W/5,mx+4*W/5); auto run=[&](const Mat&x,const Mat&v,bool back,int m){ Mat p=x.clone(),q=v.clone(); if(back){ flip(p,p,1); flip(q,q,1); } return edge(p,q,m); }; auto turn=[](const Mat&x){ Mat o; transpose(x,o); return o; };
  int l=run(a.rowRange(ys),s.rowRange(ys),false,mx),r=run(a.rowRange(ys),s.rowRange(ys),true,mx); Mat ta=turn(a.colRange(xs)),ts=turn(s.colRange(xs)); int t=run(ta,ts,false,my),b=run(ta,ts,true,my),no=-9999;
  auto shift=[&](int p,int q,int z){ return p!=no&&q!=no?(std::abs(p+q)>.05*z?9:(p-q)/2./z):p!=no?p/(double)z:q!=no?-q/(double)z:9; }; out[0]=shift(l,r,W); out[1]=shift(t,b,H); }
// text_pattern, then ink_colour: 0 = not this pattern, 1 and 2 = the two inks, 3 neither, 4 unclear
EMSCRIPTEN_KEEPALIVE int text_pattern(int photo,int ref){
  Pic&p=P[photo],&q=P[ref]; if(p.k.size()<60) return 0; vector<DMatch> m,all; BFMatcher().match(p.d,q.d,all); for(auto&x:all) if(x.distance<260) m.push_back(x); if(m.size()<60) return 0; static int h[32][36]; memset(h,0,sizeof h); vector<Point> at;
  for(auto&x:m){ auto&a=p.k[x.queryIdx],&b=q.k[x.trainIdx]; float ds=std::log2(a.size/b.size),da=std::fmod(a.angle-b.angle,360.f); if(da<0) da+=360; int i=(int)std::floor((ds+4)*4),j=(int)std::floor(da/10)%36; at.push_back({j,i}); if(i>=0&&i<32) h[i][j]++; }
  int n=-1,a=0,b=0; for(int i=0;i<32;i++) for(int j=0;j<36;j++){ int s=0; for(int x=0;x<2;x++) for(int y=0;y<2;y++) s+=h[(i-x+32)%32][(j-y+36)%36]; if(s>n){ n=s; a=i; b=j; } } if(n<PAT_POINTS||n<PAT_SHARE*m.size()) return 0;
  vector<Point> pts,hull; for(size_t i=0;i<m.size();i++) if((at[i].y==a||at[i].y==a-1)&&(at[i].x==b||at[i].x==(b+35)%36)){ auto&o=p.k[m[i].queryIdx].pt; pts.push_back({(int)o.x,(int)o.y}); }
  MB mask=MB::zeros(p.img.size()); convexHull(pts,hull); fillConvexPoly(mask,hull,1); int step=std::max(24,int(std::sqrt((double)countNonZero(mask))/10)); vector<double> hues;
  for(int y=0;y+step<=p.img.rows;y+=step) for(int x=0;x+step<=p.img.cols;x+=step){ Rect R(x,y,step,step); if(countNonZero(mask(R))<.95*R.area()) continue; M3 t=real(p.img(R)); M1 g=grey(t); vector<float> v(g.begin(),g.end()); double hi=quantile(v,.7),lo=quantile(v,.1); Vec3f c; double pmin=1e9,pmax=0;
    for(int k=0;k<3;k++){ vector<float> u,w; for(int i=0;i<step;i++) for(int j=0;j<step;j++){ if(g(i,j)>=hi) u.push_back(t(i,j)[k]); if(g(i,j)<=lo) w.push_back(t(i,j)[k]); } double paper=median(u); pmin=std::min(pmin,paper); pmax=std::max(pmax,paper); c[k]=(float)std::min(1.,std::max(0.,median(w)/paper)); }
    if(pmin<25||std::max({c[0],c[1],c[2]})-std::min({c[0],c[1],c[2]})<(pmax>252?.3:.12)) continue; Mat o(1,1,CV_32FC3,Scalar(c[0],c[1],c[2])),hs; cvtColor(o,hs,COLOR_BGR2HSV); hues.push_back(hs.at<Vec3f>(0)[0]); }
  if(hues.size()<8) return 4; double one=0,two=0; for(double x:hues){ one+=x>=INK[0]&&x<INK[1]; two+=x>=INK[2]&&x<INK[3]; } one/=hues.size(); two/=hues.size(); return std::max(one,two)>=.75?(one>=two?1:2):one+two<.25?3:4; }
}
int main(){ utils::logging::setLogLevel(utils::logging::LOG_LEVEL_SILENT); return 0; }
