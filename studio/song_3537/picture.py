"""Animated singing picture track: mouth warp per mora + beat sway/zoom. Usage: picture.py <out.mp4> [--sheet png]"""
import json,os,sys,subprocess,numpy as np,cv2
H=os.path.dirname(os.path.abspath(__file__)); TL=json.load(open(f"{H}/timeline.json")); E=TL["E"]; OFF=TL["off"]; BAR=8*E; FPS=30; K=1080/768
# closed mouths: left, mid, right, chin y   | open mouths: cx, halfwidth, top, bottom, chin
M={"b_face_2":("c",262,840,420,860,575,848,1010),"b_face_4":("c",205,885,385,893,560,885,1040),"c_explain_3":("c",315,485,380,502,432,512,570),
"c_explain_2":("c",320,441,378,455,434,452,520),"d_shake_2":("c",312,372,360,395,402,402,450),"d_shake_4":("c",360,335,402,350,446,363,405),
"e_fly_3":("c",378,618,434,635,482,624,670),"e_fly_1":("c",248,600,286,608,320,590,643),"f_deliver_2":("c",372,592,405,597,440,595,632),"f_deliver_4":("c",362,468,400,472,432,468,510),
"a_crash_4":("o",392,58,300,468,500),"a_crash_1":("o",285,60,590,712,752),"g_chest_2":("o",315,55,315,432,470),"g_chest_4":("o",405,55,285,400,432)}
# (start bar, still, focus x, focus y (0-1), zoom start, zoom end, shake)
CUTS=[(0,"a_crash_4",.5,.33,1.0,1.10,34),(1,"a_crash_1",.42,.42,1.12,1.3,20),(2,"b_face_2",.53,1.0,1.18,1.27,0),(3,"b_face_4",.49,1.0,1.27,1.36,0),(4,"b_face_2",.54,1.0,1.36,1.5,0),
(5,"c_explain_3",.5,.38,1.0,1.10,14),(7,"c_explain_2",.5,.33,1.12,1.0,0),(9,"d_shake_2",.5,.4,1.0,1.07,18),(10,"d_shake_4",.6,.35,1.0,1.10,26),
(11,"e_fly_3",.55,.45,1.5,1.12,20),(13,"e_fly_1",.38,.4,1.15,1.4,0),(15,"f_deliver_2",.53,.45,1.3,1.5,34),(16,"f_deliver_4",.53,.34,1.4,1.6,16),(17,"g_chest_2",.42,.28,1.12,1.3,26),(19,"g_chest_4",.52,.3,1.0,1.08,24)]
V={}
for v,s in {"a":"あかがさざただなはばぱまやらわ","i":"いきぎしじちぢにひびぴみり","u":"うくぐすずつづぬふぶぷむゆる","e":"えけげせぜてでねへべぺめれ","o":"おこごそぞとどのほぼぽもよろを"}.items():
    for c in s: V[c]=v
V.update({"じゅ":"u","しゅ":"u","じょ":"o","しょ":"o","ちょ":"o"}); OP={"a":1,"e":.72,"o":.8,"i":.42,"u":.38}
N=int(TL["end"]*FPS); T8=240; raw=np.zeros(int(TL["end"]*T8)+T8)
for m in TL["moras"]:
    o=OP.get(V.get(m["m"]),0 if m["m"]=="っ" else .1); a=int((m["t"]-.02)*T8); b=int((m["t"]+m["d"]*(.8 if m["d"]>E*1.5 else .68))*T8); raw[a:b]=o
    raw[b:int((m["t"]+m["d"])*T8)]=o*.3
o=0; env=np.zeros_like(raw)
for i,r in enumerate(raw): o+=(r-o)*(1-np.exp(-1/(T8*(.022 if r>o else .035)))); env[i]=o
img={k:cv2.resize(cv2.imread(f"{H}/../live_3537/stills/{k}.jpg"),(1080,1890),interpolation=cv2.INTER_LANCZOS4) for k in M}
ss=lambda x:np.clip(x,0,1)**2*(3-2*np.clip(x,0,1))
def mouth(k,a):
    im=img[k]; m=M[k]
    if m[0]=="c":
        x0,y0,x1,y1,x2,y2,ch=[v*K for v in m[1:]]; hw=(x2-x0)/2; ext=(ch-y1)*.9; X0=int(x0-hw*.5);X1=int(x2+hw*.5); Y0=int(min(y0,y1,y2)-10);Y1=int(ch+ext+5)
        X0,Y0=max(X0,0),max(Y0,0); xs=np.arange(X0,min(X1,1080),dtype=np.float32); ys=np.arange(Y0,min(Y1,1890),dtype=np.float32)
        p=np.polyfit([x0,x1,x2],[y0,y1,y2],2); u=np.clip((xs-x0)/(x2-x0),0,1); L=np.polyval(p,np.clip(xs,x0,x2)); cc=(xs-(x0+x2)/2)/hw
        D=a*hw*.50*np.sqrt(np.clip(1-np.abs(cc/.88)**2.4,0,1)); J=a*hw*.50*ss((1.45-np.abs(cc))/.75)     # gap, jaw drop
        J=np.maximum(J,D); XX,YY=np.meshgrid(xs,ys); c=L; e=ch+ext
        # below the lower lip: source = shifted up by J, relaxing to 0 at e
        rel=np.clip((YY-(c+D))/(e-(c+D)),0,1); sy=np.where(YY<=c,YY,np.where(YY<c+D,c,c+rel*(e-c)))
        sy=np.where(D<.5,np.where(YY<=c,YY,c+np.clip((YY-c)/(e-c),0,1)**(1+.35*J/(hw*.5+1e-6)*.6)*(e-c)),sy)
        out=cv2.remap(im,XX,sy.astype(np.float32),cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
        q=(YY-c)/np.maximum(D,1); inside=((YY>c)&(YY<c+D)).astype(np.float32); inside=cv2.GaussianBlur(inside,(0,0),max(1.2,hw*.012))
        col=np.zeros_like(out); col[:]=(16,12,34)
        tg=ss((q-.45)/.35)*ss((.75-np.abs(cc))/.4); col=col*(1-tg[...,None])+np.array([70,62,140],np.float32)*tg[...,None]
        th=np.clip(hw*.13/np.maximum(D,1),0,.45); nt=np.abs(np.sin((xs-x0)/hw*8.5)); tt=(ss((th*(.72+.28*nt)-q)/.06)*ss((.8-np.abs(cc))/.1))
        shade=(150+45*(1-q))[...,None]; col=col*(1-tt[...,None])+np.concatenate([shade*.70,shade*.92,shade],-1)*tt[...,None]
        r=im.copy(); r[Y0:Y0+len(ys),X0:X0+len(xs)]=np.clip(out*(1-inside[...,None])+col*inside[...,None],0,255).astype(np.uint8); return r
    cx,hw,t,b,ch=[v*K for v in m[1:]]; c=(1-a)*(b-t)*.62; e=ch+(ch-t)*.45; X0,X1=max(0,int(cx-hw*2.6)),min(1080,int(cx+hw*2.6)); Y0,Y1=int(t),int(e)
    XX,YY=np.meshgrid(np.arange(X0,X1,dtype=np.float32),np.arange(Y0,Y1,dtype=np.float32)); C=c*ss((2.5-np.abs((XX-cx)/hw))/1.3)
    sy=np.where(YY<b-C,t+(YY-t)*(b-t)/(b-C-t),np.where(YY<ch-C,YY+C,ch+(YY-(ch-C))*(e-ch)/(e-ch+C)))
    r=im.copy(); r[Y0:Y1,X0:X1]=cv2.remap(im,XX,sy.astype(np.float32),cv2.INTER_CUBIC); return r
def frame(n):
    t=n/FPS; i=max(j for j,c in enumerate(CUTS) if t>=(0 if j==0 else OFF*E+c[0]*BAR-.02)); b0,k,fx,fy,z0,z1,sh=CUTS[i]
    s=0 if i==0 else OFF*E+b0*BAR-.02; e=OFF*E+CUTS[i+1][0]*BAR if i+1<len(CUTS) else TL["end"]; u=(t-s)/(e-s); q=t-s
    a=env[int(t*T8)]
    if t>TL["end"]-2.2: a=max(a,.9*np.exp(-(t-TL["end"]+2.2)*1.2)+.1*abs(np.sin(t*9)))
    im=mouth(k,float(a)); bt=(t-OFF*E)/(2*E); ph=bt%1
    z=1.075*(z0+(z1-z0)*u)*(1+.14*np.exp(-q*11))*(1+.028*np.exp(-ph*5)); ang=1.7*np.sin(np.pi*bt)
    dx=sh*np.exp(-q*4)*np.sin(q*63)+10*np.sin(np.pi*bt); dy=sh*np.exp(-q*4)*np.sin(q*49)-12*abs(np.sin(np.pi*bt))
    z*=1.03; px,py=fx*1080,fy*1890; A=cv2.getRotationMatrix2D((px,py),ang,z); A[0,2]+=dx; A[1,2]+=(1920-1890)*fy+dy
    # keep the frame covered: replicate only guards sub-pixel gaps
    lim=np.array([[0,0,1],[1080,0,1],[1080,1920,1],[0,1920,1]],float).T; inv=np.vstack([A,[0,0,1]]); p=np.linalg.inv(inv)@lim
    ox=max(0,-p[0].min())-max(0,p[0].max()-1080); oy=max(0,-p[1].min())-max(0,p[1].max()-1890); A[:,2]-=A[:,:2]@np.array([ox,oy])
    return cv2.warpAffine(im,A,(1080,1920),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT_101)
if __name__=="__main__":
    if "--sheet" in sys.argv:
        fr=[]
        for j,c in enumerate(CUTS):
            s=OFF*E+c[0]*BAR; cand=[s+x/30 for x in range(3,45)]; fr+=[frame(int(max(cand,key=lambda t:env[int(t*T8)])*30)),frame(int(min(cand,key=lambda t:env[int(t*T8)])*30))]
        fr=[cv2.resize(f,(270,480)) for f in fr]; fr+=[fr[0]*0]*(-len(fr)%10); cv2.imwrite(sys.argv[-1],np.vstack([np.hstack(fr[i:i+10]) for i in range(0,len(fr),10)])); sys.exit()
    W=4; me=[a for a in sys.argv if a.startswith("--part=")]
    if not me:
        ps=[subprocess.Popen([sys.executable,__file__,f"{H}/seg/p{w}.mp4",f"--part={w}"]) for w in range(W)]; assert not any(p.wait() for p in ps)
        open(f"{H}/seg/l.txt","w").write("".join(f"file 'p{w}.mp4'\n" for w in range(W))); subprocess.run(["ffmpeg","-y","-loglevel","error","-f","concat","-i",f"{H}/seg/l.txt","-c","copy",sys.argv[1]],check=True); sys.exit()
    cv2.setNumThreads(1); w=int(me[0][7:]); p=subprocess.Popen(["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","bgr24","-s","1080x1920","-r","30","-i","-","-c:v","libx264","-crf","15","-preset","veryfast","-pix_fmt","yuv420p",sys.argv[1]],stdin=subprocess.PIPE)
    for n in range(N*w//W,N*(w+1)//W): p.stdin.write(frame(n).tobytes())
    p.stdin.close(); sys.exit(p.wait())
