"""Builds jogo/modelos/onca.npz: the Onca SUV of 1.7.0 (replaces the hybrid muscle car).
Run from the repo root: python3 ferramentas/suv_onca.py (wheels come from touro.npz)."""
import pathlib
import numpy as np
R=str(pathlib.Path(__file__).resolve().parent.parent/'jogo'/'modelos')+'/'
V,F,C=[],[],[]
PAINT=np.array((226,158,22.));BLK=np.array((30,30,32.));PLASTIC=np.array((48,46,44.));CHROME=np.array((188,192,200.))
DUST=np.array((150,118,82.))
rng=np.random.default_rng(7)
def noise(p):
    return (np.sin(p[0]*23.1+p[2]*11.7)+np.sin(p[1]*31.3-p[2]*19.9)+np.sin(p[2]*7.3+p[0]*5.1))/3
def tri(a,b,c,col):
    n=len(V);V.extend([a,b,c]);F.append((n,n+1,n+2));C.append(np.clip(col,0,255))
def adaptive(a,b,c,colf,d):
    if d>0:
        s=[colf(a*.9+(b+c)*.05),colf(b*.9+(a+c)*.05),colf(c*.9+(a+b)*.05),colf((a+b+c)/3)]
        if max(np.abs(x-s[3]).sum() for x in s[:3])>75:
            ab,bc,ca=(a+b)/2,(b+c)/2,(c+a)/2
            for t in ((a,ab,ca),(ab,b,bc),(ca,bc,c),(ab,bc,ca)): adaptive(*t,colf,d-1)
            return
    tri(a,b,c,colf((a+b+c)/3))
def grid(P,colf):                       # P: (nu,nv,3); triangles are split where the paint changes
    for i in range(P.shape[0]-1):
        for j in range(P.shape[1]-1):
            q=[P[i,j],P[i+1,j],P[i+1,j+1],P[i,j+1]]
            for t in ((0,1,2),(0,2,3)): adaptive(*[q[k] for k in t],colf,2)
def paint(m,base=PAINT):
    col=base*(1+.025*noise(m*2.3))
    d=np.clip((.88-m[1])/.45,0,1)+ .45*np.clip((-1.2-m[2])/.9,0,1)*np.clip((1.3-m[1]),0,1)
    d=np.clip(d*(.7+.35*noise(m)),0,.65)
    if noise(m*6)>.55: d=min(.85,d*1.25)
    return col*(1-d)+DUST*d
ZW=(1.36,-1.34);RW=.43
def interp(z,t): t=np.array(t); return np.interp(z,t[:,0],t[:,1])
WID=[(-2.12,.84),(-1.9,.92),(-1.2,.93),(0,.90),(1.2,.93),(1.8,.90),(2.12,.76)]
TOP=[(-2.12,1.10),(-1.6,1.13),(.4,1.12),(1.0,1.08),(1.7,.99),(2.0,.90),(2.12,.80)]
BOT=[(-2.12,.58),(-1.9,.44),(1.9,.44),(2.12,.54)]
def ybot(z):
    y=interp(z,BOT)
    for w in ZW:
        d=abs(z-w); r=RW+.09
        if d<r: y=max(y,.40+np.sqrt(r*r-d*d))
    return y
def section(z):
    w,t,b=interp(z,WID),interp(z,TOP),ybot(z); b=min(b,t-.06)
    pts=[]
    for s in np.linspace(0,1,15):       # flank, bottom -> shoulder
        y=b+(t-.05-b)*s
        bulge=1-.05*(2*s-1)**4 - (.025 if .70<y<.76 else 0)
        pts.append((w*bulge,y))
    pts+= [(w*.93,t-.01),(w*.86,t),(w*.62,t+.025),(w*.45,t+.055),(w*.25,t+.05),(0,t+.045)]
    return pts
zs=np.linspace(-2.12,2.12,150)
def bodycol(m):
    x,y,z=m
    if y<ybot(z)+.07 or y<.58: return paint(m,PLASTIC)
    for s in (-.94,.02,.98):            # door gaps
        if abs(z-s)<.016 and y<1.09 and abs(x)>.7: return BLK
    if y>interp(z,TOP)-.015 and z>.95:
        if .22<abs(x)<.36 and 1.2<z<1.75: return BLK if int(z*28)%2 else PLASTIC   # hood vents
        if abs(x)<.17: return paint(m,BLK*1.3)
    if abs(x)>.7:
        k=y-(.80+.10*(z+2)/4)
        if -.045<k<.045: return paint(m,BLK*1.2)
        if .065<k<.09: return paint(m,np.array((238,232,214.)))
        for s in (-1,):
            pass
        du,dv=z-.50,y-.86
        if du*du+dv*dv<.20**2 and -.9<z<.97:
            seg=lambda a,b,c,d: a<du*np.sign(x)*-1<b and c<dv<d
            six=seg(-.085,.085,.075,.12) or seg(-.085,.085,-.022,.022) or seg(-.085,.085,-.12,-.075) or seg(-.085,-.04,-.12,.12) or seg(.04,.085,-.12,0)
            return BLK if six else np.array((236,234,226.))
    return paint(m)
for sx in (1,-1):
    P=np.array([[(sx*x,y,z) for x,y in section(z)] for z in zs]); grid(P,bodycol)
for z,dirz in ((-2.12,-1),(2.12,1)):
    s=section(z); L=np.array([(-x,y,z) for x,y in s]); Rr=np.array([(x,y,z) for x,y in s])
    P=np.array([L+(Rr-L)*t for t in np.linspace(0,1,40)]); grid(P,lambda m:paint(m))
# underside / wheel wells
P=np.array([[(x,ybot(z)+.005,z) for x in np.linspace(-.9*interp(z,WID),.9*interp(z,WID),5)] for z in zs]); grid(P,lambda m:BLK*.8)
# greenhouse
ROOF=[(-2.06,1.12),(-1.97,1.62),(-1.82,1.80),(-1.2,1.85),(-.2,1.86),(.28,1.81),(.48,1.70),(1.02,1.08)]
zc=np.linspace(-2.06,1.02,130)
def cab(z):
    h=interp(z,ROOF); base=interp(z,TOP)-.02; w0=interp(z,WID)*.90
    pts=[]
    for s in np.linspace(0,1,16): pts.append((w0-(w0-.72)*s**1.2*min(1,(h-base)/.7),base+(h-.07-base)*s))
    wt=pts[-1][0]
    pts+=[(wt-.035,h-.025),(wt-.10,h)]+[(x,h+.035*(1-(x/(wt-.1))**2)) for x in np.linspace(wt-.18,0,12)]
    return pts
def glass(m):
    k=np.clip((m[1]-1.15)/.65,0,1)
    col=np.array((24,34,46.))*(1-k)+np.array((92,126,160.))*k
    if abs(((m[2]*.9+m[1]*1.4+abs(m[0])*.2)%1.35)-.5)<.07: col=col+34
    return col
def cabcol(m):
    x,y,z=m; h=interp(z,ROOF); base=interp(z,TOP)
    side=abs(x)>.70 and y<h-.085
    if z>.40 and not side:              # windshield
        if abs(x)<.68 and 1.15<y<1.74: return glass(m)
        return BLK if abs(x)<.72 else paint(m)
    if z<-1.9 and not side:
        if abs(x)<.64 and 1.27<y<1.70: return glass(m)
        return paint(m)
    if side and base+.09<y<min(h-.14,1.70):
        edge=.80-(y-1.17)*.95
        for a,b in ((-1.72,-1.08),(-.94,-.06),(.07,min(.93,edge))):
            if a<z<b: return glass(m)
            if a-.035<z<b+.035: return BLK
    if side and (-1.02<z<-.98 or .0<z<.04): return BLK
    return paint(m) if y<1.77 else paint(m,PAINT*.0+np.array((236,232,220.)))
for sx in (1,-1):
    P=np.array([[(sx*x,y,z) for x,y in cab(z)] for z in zc]); grid(P,cabcol)
def box(c,s,col,dust=False):
    c=np.array(c,float); h=np.array(s,float)/2
    for ax in range(3):
        for sg in (-1,1):
            o=[a for a in range(3) if a!=ax]
            P=np.zeros((5,5,3))
            for i,u in enumerate(np.linspace(-1,1,5)):
                for j,v in enumerate(np.linspace(-1,1,5)):
                    p=c.copy(); p[ax]+=sg*h[ax]; p[o[0]]+=u*h[o[0]]; p[o[1]]+=v*h[o[1]]; P[i,j]=p
            sh={0:.9,1:1.08 if sg>0 else .7,2:.95}[ax]
            grid(P,(lambda m,sh=sh: paint(m,np.array(col)*sh)) if dust else (lambda m,sh=sh:np.array(col)*sh))
def tube(a,b,r,col,n=10):
    a,b=np.array(a,float),np.array(b,float); d=(b-a)/np.linalg.norm(b-a)
    u=np.cross(d,(0,1,0) if abs(d[1])<.9 else (1,0,0)); u/=np.linalg.norm(u); v=np.cross(d,u)
    P=np.array([[p+r*(np.cos(t)*u+np.sin(t)*v) for t in np.linspace(0,2*np.pi,n)] for p in (a,b)])
    grid(P,lambda m:np.array(col)*(1.0+.25*(m[1]-(a[1]+b[1])/2)/r*.5))
# fender flares
for w in ZW:
    for sx in (-1,1):
        x0=interp(w,WID)
        th=np.linspace(-.12,np.pi+.12,40)
        P=np.array([[(sx*xx,.40+rr*np.sin(t),w+rr*np.cos(t)) for xx,rr in ((x0-.07,.515),(x0+.012,.515),(x0+.016,.555),(x0-.045,.60))] for t in th])
        grid(P,lambda m:paint(m))
for sx in (-1,1):
    tube((sx*.98,.43,-.78),(sx*.98,.43,.80),.055,CHROME*.75)        # side step
    for z in (-.5,.5): tube((sx*.80,.48,z),(sx*.97,.43,z),.025,BLK)
    box((sx*1.04,1.24,.84),(.16,.15,.08),PAINT,True); tube((sx*.86,1.15,.86),(sx*1.0,1.2,.84),.025,BLK)
    box((sx*1.04,1.24,.795),(.12,.11,.01),(120,150,180))
    for z in (-.78,.17): box((sx*.915,1.0,z),(.025,.035,.15),CHROME)
    # roof rack
    tube((sx*.58,1.97,-1.72),(sx*.58,1.97,.18),.025,BLK)
    for z in (-1.65,-.8,.1): tube((sx*.58,1.84,z),(sx*.58,1.97,z),.02,BLK)
    # headlights, tail lights
    box((sx*.55,.82,2.125),(.30,.15,.04),BLK); box((sx*.60,.82,2.15),(.13,.10,.03),(255,244,196)); box((sx*.45,.82,2.15),(.09,.09,.03),(226,234,240))
    box((sx*.76,.82,2.10),(.07,.12,.06),(240,140,20))
    box((sx*.76,.94,-2.13),(.14,.30,.05),(200,22,20)); box((sx*.76,.84,-2.16),(.12,.06,.02),(235,235,230))
    box((sx*.52,.34,-1.82),(.30,.34,.03),BLK); box((sx*.66,.36,.86),(.24,.28,.03),BLK)
for z in (-1.65,-1.2,-.75,-.3,.1): tube((-.58,1.97,z),(.58,1.97,z),.018,BLK)
box((.0,2.02,-1.05),(.7,.09,.55),(92,98,70)); box((0,2.075,-1.05),(.72,.02,.06),BLK)
for x in (-.36,-.12,.12,.36):
    tube((x,2.02,.16),(x,2.02,.26),.085,BLK,12); box((x,2.02,.268),(.10,.10,.012),(255,240,180))
# grille, bumpers, skid plate, push bar
box((0,.82,2.12),(.66,.24,.04),BLK)
for y in (.75,.82,.89): box((0,y,2.15),(.62,.022,.02),CHROME)
box((0,.82,2.17),(.12,.10,.01),PAINT)
box((0,.57,2.14),(1.62,.19,.17),PLASTIC); box((0,.43,2.08),(1.0,.09,.20),CHROME*.8,True)
for y in (.62,.92): tube((-.40,y,2.28),(.40,y,2.28),.03,BLK)
for x in (-.40,.40): tube((x,.52,2.22),(x,.92,2.28),.03,BLK)
box((0,.57,-2.15),(1.66,.20,.16),PLASTIC); box((.55,.40,-2.12),(.12,.12,.18),CHROME*.6)
box((-.52,.70,-2.145),(.34,.13,.01),(230,230,222))
# spare wheel on the tailgate
def disc(z0,z1,r,col):
    t=np.linspace(0,2*np.pi,29); c=np.array((.14,1.0,0))
    grid(np.array([[c+(r*np.cos(a),r*np.sin(a),z) for a in t] for z in (z0,z1)]),lambda m:col*(1+.12*(int(np.arctan2(m[1]-1,m[0]-.14)*9)%2)))
    grid(np.array([[c+(rr*np.cos(a),rr*np.sin(a),z1) for a in t] for rr in (r,0.001)]),lambda m:col)
disc(-2.12,-2.36,.37,BLK*1.05); disc(-2.30,-2.38,.22,CHROME); disc(-2.36,-2.40,.07,BLK)
for sx in (-1,1): tube((sx*.3,1.16,1.12),(sx*.02,1.13,1.0),.012,BLK)
tube((-.7,1.1,1.25),(-.7,2.25,.55),.014,BLK)                       # antenna / snorkel
def save(path):
    out=dict(v=np.array(V,np.float32),f=np.array(F,np.int32),c=np.array(C).astype(np.uint8))
    d=dict(np.load(R+'touro.npz')); eix=[];rad=[]
    for i in range(4):
        sx=np.sign(d['eixos'][i][0]); fr=bool(d['frente'][i]); k=RW/float(d['raios'][i])
        eix.append((sx*.84,RW,ZW[0] if fr else ZW[1])); rad.append(RW)
        w=d[f'r{i}v']; out[f'r{i}v']=((w-(w.max(0)+w.min(0))/2)*k).astype(np.float32);out[f'r{i}f']=d[f'r{i}f'];out[f'r{i}c']=d[f'r{i}c']
    out.update(eixos=np.array(eix,np.float32),raios=np.array(rad,np.float32),frente=d['frente'])
    np.savez_compressed(path,**out); print(len(F),'tris')
save(R+'onca.npz')
