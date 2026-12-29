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
struct Reg{ int n=0; Mat M; Mat flat; Mat seen; double zoom=0; };
static std::map<int,Pic> P; static std::map<int,Reg> G; static int nextId=1;
static Rect box(double l,double t,double r,double b){ int x=int(l*W),y=int(t*H); return Rect(x,y,int(r*W)-x,int(b*H)-y); }
static vector<Point2f> card(){ return {{0,0},{(float)W,0},{(float)W,(float)H},{0,(float)H}}; }
static void flatten(const Pic&p,const Mat&M,int n,double area,Reg&g){
  Mat f,s; warpPerspective(p.img,f,M,Size(W,H),INTER_LINEAR); f.convertTo(g.flat,CV_32F);
  warpPerspective(Mat(p.img.size(),CV_8U,Scalar(255)),s,M,Size(W,H),INTER_NEAREST); erode(s>0,g.seen,Mat::ones(5,5,CV_8U)); g.n=n; M.copyTo(g.M); g.zoom=std::sqrt(area/(W*H));
}
extern "C" {
EMSCRIPTEN_KEEPALIVE uint8_t* buf(int n){ return (uint8_t*)malloc(n); }
EMSCRIPTEN_KEEPALIVE void unbuf(uint8_t*p){ free(p); }
// pixels as the canvas gives them (RGBA). kind 0 = SIFT, 1 = ORB. asCard resizes to the reference frame.
EMSCRIPTEN_KEEPALIVE int load(uint8_t*px,int w,int h,int features,double contrast,int kind,int asCard){
  Mat a(h,w,CV_8UC4,px),b,g; cvtColor(a,b,COLOR_RGBA2BGR); Pic p; if(asCard&&(w!=W||h!=H)) resize(b,p.img,Size(W,H),0,0,INTER_AREA); else p.img=b;
  cvtColor(p.img,g,COLOR_BGR2GRAY);
  if(kind==0) SIFT::create(features,3,contrast)->detectAndCompute(g,noArray(),p.k,p.d); else ORB::create(features,1.2f,10,31,0,2,ORB::HARRIS_SCORE,31,8)->detectAndCompute(g,noArray(),p.k,p.d);
  P[nextId]=p; return nextId++; }
EMSCRIPTEN_KEEPALIVE int descriptors(int id,uint8_t*o){ Mat&d=P[id].d; memcpy(o,d.data,d.total()*d.elemSize()); return d.rows; }
EMSCRIPTEN_KEEPALIVE int points(int id){ return (int)P[id].k.size(); }
EMSCRIPTEN_KEEPALIVE void drop(int id){ P.erase(id); G.erase(id); }
// out: 9 numbers of the homography, zoom. Returns the matching points, 0 when nothing lines up. l,t,r,b = artwork box.
EMSCRIPTEN_KEEPALIVE int reg(int photo,int ref,double ratio,double l,double t,double r,double b,double*out){
  Pic&p=P[photo],&q=P[ref]; if(p.k.size()<8||q.k.size()<8) return 0; bool bin=p.d.type()==CV_8U;
  vector<vector<DMatch>> m; BFMatcher(bin?NORM_HAMMING:NORM_L2).knnMatch(q.d,p.d,m,2); vector<Point2f> s,d;
  for(auto&x:m) if(x.size()==2&&x[0].distance<ratio*x[1].distance){ s.push_back(p.k[x[0].trainIdx].pt); d.push_back(q.k[x[0].queryIdx].pt); }
  if(s.size()<8) return 0; Mat ok,M=findHomography(s,d,USAC_MAGSAC,4.0,ok,5000,.999); if(M.empty()) return 0;
  Rect A=box(l,t,r,b); std::set<std::pair<int,int>> u; for(size_t i=0;i<s.size();i++) if(ok.at<uchar>((int)i)&&d[i].x>A.x&&d[i].x<A.x+A.width&&d[i].y>A.y&&d[i].y<A.y+A.height) u.insert({cvRound(s[i].x),cvRound(s[i].y)});
  int n=(int)u.size(); if(n<12) return 0; if(std::abs(determinant(M))<1e-300) return 0;
  vector<Point2f> c; perspectiveTransform(card(),c,M.inv()); double area=contourArea(c); if(!isContourConvex(c)||area<8000||contourArea(c,true)<0) return 0;
  Reg g; flatten(p,M,n,area,g); G[photo]=g; for(int i=0;i<9;i++) out[i]=M.at<double>(i/3,i%3); out[9]=g.zoom; return n; }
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
EMSCRIPTEN_KEEPALIVE int refine(int photo,int ref,double*out){
  Pic&p=P[photo],&q=P[ref]; Reg&g=G[photo]; Size z(W/2,H/2);
  auto half=[&](const Mat&a){ Mat x,y; if(a.depth()!=CV_8U){ Mat c=max(min(a,255.),0.); vector<Mat> v; split(c,v); for(auto&e:v){ Mat f(e.size(),CV_8U); for(int i=0;i<e.rows;i++) for(int j=0;j<e.cols;j++) f.at<uchar>(i,j)=(uchar)e.at<float>(i,j); e=f; } merge(v,x);} else x=a; cvtColor(x,y,COLOR_BGR2GRAY); resize(y,y,z,0,0,INTER_AREA); GaussianBlur(y,y,Size(),1.5); return y; };
  Mat m,K=Mat::eye(3,3,CV_32F); resize(g.seen,m,z,0,0,INTER_NEAREST); bool moved=true;
  try{ findTransformECC(half(q.img),half(g.flat),K,MOTION_HOMOGRAPHY,TermCriteria(3,40,1e-5),m,1); }catch(const cv::Exception&){ moved=false; }
  if(moved){ Mat S=Mat::diag(Mat(Vec3d(2,2,1))),k; K.convertTo(k,CV_64F); k=S*k*S.inv(); vector<Point2f> c,o=card(); perspectiveTransform(o,c,k); double e=0; for(int i=0;i<4;i++) e=std::max(e,(double)std::max(std::abs(c[i].x-o[i].x),std::abs(c[i].y-o[i].y)));
    if(e<=45){ Mat M=k.inv()*g.M; flatten(p,M,g.n,g.zoom*g.zoom*W*H,g); } }
  // blur_of
  double best=1e9,bs=0; if(countNonZero(g.seen)<5000) bs=9; else { Mat u,a,r; g.flat.convertTo(u,CV_8U,1,-.5); cvtColor(u,a,COLOR_BGR2GRAY); a.convertTo(a,CV_32F); cvtColor(q.img,r,COLOR_BGR2GRAY); r.convertTo(r,CV_32F);
    for(double s:{.4,.8,1.2,1.7,2.3,3.,4.,5.5,7.5}){ Mat b; GaussianBlur(r,b,Size(),s); double n=0,sx=0,sy=0,xx=0,xy=0; for(int i=0;i<H;i++) for(int j=0;j<W;j++) if(g.seen.at<uchar>(i,j)){ double x=b.at<float>(i,j),y=a.at<float>(i,j); n++; sx+=x; sy+=y; xx+=x*x; xy+=x*y; }
      double k=(n*xy-sx*sy)/(n*xx-sx*sx),c=(sy-k*sx)/n,e=0; for(int i=0;i<H;i++) for(int j=0;j<W;j++) if(g.seen.at<uchar>(i,j)) e+=std::abs(k*b.at<float>(i,j)+c-a.at<float>(i,j)); e/=n; if(e<best){ best=e; bs=s; } } }
  for(int i=0;i<9;i++) out[i]=g.M.at<double>(i/3,i%3); out[9]=bs; return moved; }
// relight: per colour ref*(a+bx+cy)+d fitted where both references agree
static Mat relight(const Mat&q,const Mat&ref,const Mat&use,vector<Mat> im,vector<Mat>&res){
  vector<Point> pts; for(int i=0;i<H;i++) for(int j=0;j<W;j++) if(use.at<uchar>(i,j)){ auto v=q.at<Vec3f>(i,j); if(std::max({v[0],v[1],v[2]})<250) pts.push_back({j,i}); }
  int k=std::max<int>(1,(int)pts.size()/6000); vector<Point> s; for(size_t i=0;i<pts.size();i+=k) s.push_back(pts[i]); double C[3][4]; int n=(int)s.size();
  for(int c=0;c<3;c++){ vector<double> w(n,1); Mat co; for(int it=0;it<4;it++){ Matx44d A=Matx44d::zeros(); Vec4d B(0,0,0,0); for(int i=0;i<n;i++){ double r=ref.at<Vec3f>(s[i])[c],t=q.at<Vec3f>(s[i])[c],ww=w[i]*w[i]; Vec4d a(r,r*(s[i].x/(double)W-.5),r*(s[i].y/(double)H-.5),40); for(int x=0;x<4;x++){ B[x]+=ww*a[x]*t; for(int y=0;y<4;y++) A(x,y)+=ww*a[x]*a[y]; } }
      solve(Mat(A),Mat(B),co,DECOMP_SVD); for(int i=0;i<n;i++){ double r=ref.at<Vec3f>(s[i])[c],t=q.at<Vec3f>(s[i])[c]; double e=std::abs(r*(co.at<double>(0)+co.at<double>(1)*(s[i].x/(double)W-.5)+co.at<double>(2)*(s[i].y/(double)H-.5))+40*co.at<double>(3)-t); w[i]=std::sqrt(1/(1+(e/12)*(e/12))); } }
    for(int x=0;x<4;x++) C[c][x]=co.at<double>(x); }
  for(auto&a:im){ Mat o(H,W,CV_32FC3); for(int i=0;i<H;i++) for(int j=0;j<W;j++){ Vec3f v=a.at<Vec3f>(i,j),z; for(int c=0;c<3;c++) z[c]=(float)std::min(255.,std::max(0.,v[c]*(C[c][0]+C[c][1]*(j/(double)W-.5)+C[c][2]*(i/(double)H-.5))+40*C[c][3])); o.at<Vec3f>(i,j)=z; } res.push_back(o); }
  return Mat(); }
// Which of two references does one box of the photo look like? out[0]=t (0 = a, 1 = b), out[1]=ea, out[2]=eb, out[3]=dn. Returns 1 a, 2 b, 3 neither, 4 unclear, 5 not visible, 0 no difference
EMSCRIPTEN_KEEPALIVE int compare(int photo,int a,int b,double blur,double l,double t,double r,double bt,double*out){
  Reg&g=G[photo]; Mat A,B; double s=std::max(blur,.4); GaussianBlur(P[a].img,A,Size(),s); GaussianBlur(P[b].img,B,Size(),s); A.convertTo(A,CV_32F); B.convertTo(B,CV_32F);
  auto mx=[](const Mat&x,const Mat&y){ Mat d; absdiff(x,y,d); Mat o(H,W,CV_32F); for(int i=0;i<H;i++) for(int j=0;j<W;j++){ auto v=d.at<Vec3f>(i,j); o.at<float>(i,j)=std::max({v[0],v[1],v[2]}); } return o; };
  Mat diff=mx(A,B),same=(diff<6)&g.seen,fl=mx(g.flat,Mat::zeros(H,W,CV_32FC3)); bool lit=countNonZero(same&(fl<250))>4000; Mat LA=A,LB=B; if(lit){ vector<Mat> o; relight(g.flat,A,same,{A,B},o); LA=o[0]; LB=o[1]; }
  double noise=12; if(lit){ vector<float> v; for(int i=0;i<H;i++) for(int j=0;j<W;j++) if(same.at<uchar>(i,j)) for(int c=0;c<3;c++) v.push_back(std::abs(g.flat.at<Vec3f>(i,j)[c]-LA.at<Vec3f>(i,j)[c])); auto m=v.begin()+v.size()/2; std::nth_element(v.begin(),m,v.end()); noise=*m; }
  Rect R=box(l,t,r,bt); Mat fa,fb; P[a].img.convertTo(fa,CV_32F); P[b].img.convertTo(fb,CV_32F); if(countNonZero(mx(fa,fb)(R)>40)<60) return 0; if(countNonZero(g.seen(R))<.8*R.area()) return 5;
  vector<Point> act; double md=0; for(int i=R.y;i<R.y+R.height;i++) for(int j=R.x;j<R.x+R.width;j++) if(g.seen.at<uchar>(i,j)&&diff.at<float>(i,j)>18){ act.push_back({j,i}); md+=diff.at<float>(i,j); }
  if(act.size()<40||md/act.size()<14+2.5*noise) return 4; double best=1e18,ea=0,eb=0,T=0,dn=0;
  for(int dy=-3;dy<=3;dy++) for(int dx=-3;dx<=3;dx++){ double x=0,y=0,vv=0,dv=0,av=0; for(auto&q:act){ int i=q.y-dy,j=q.x-dx; Vec3f z=(i>=0&&i<H&&j>=0&&j<W)?g.flat.at<Vec3f>(i,j):Vec3f(0,0,0),u=LA.at<Vec3f>(q),w=LB.at<Vec3f>(q); for(int c=0;c<3;c++){ double da=z[c]-u[c],db=z[c]-w[c],v=w[c]-u[c]; x+=std::abs(da); y+=std::abs(db); vv+=v*v; dv+=da*v; av+=std::abs(v); } }
    double n=act.size()*3.; if(std::min(x,y)/n<best){ best=std::min(x,y)/n; ea=x/n; eb=y/n; T=dv/vv; dn=av/n; } }
  out[0]=T; out[1]=ea; out[2]=eb; out[3]=dn; return T<.33&&ea<.6*dn?1:T>.67&&eb<.6*dn?2:std::min(ea,eb)>.75*dn?3:4; }
}
int main(){ utils::logging::setLogLevel(utils::logging::LOG_LEVEL_SILENT); return 0; }
