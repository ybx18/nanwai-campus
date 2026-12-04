import sys, math; sys.stdout.reconfigure(encoding='utf-8')
import numpy as np, cv2
from PIL import Image
import importlib, layout as LY
importlib.reload(LY)
p=r'F:/documents/Tencent Files/2156002378/nt_qq/nt_data/Pic/2026-11/Ori/ef2c02763e380a26570a1e57f05c3671.JPG'
a=np.asarray(Image.open(p).convert('RGB')).astype(int)
R,G,B=a[:,:,0],a[:,:,1],a[:,:,2]
roof=((B>R+12)&(B>85)&(R<140)&(B<200)&(G<B+10)).astype('uint8')*255
roof=cv2.morphologyEx(roof,cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(5,5)),iterations=2)
ys,xs=np.nonzero(roof>0); pts=np.stack([xs,ys],1).astype(float)
def w2p(x,z):
    u=x/LY.K+LY.U0; v=z/LY.K+LY.V0
    return np.array([u*LY.COS-v*LY.SIN, u*LY.SIN+v*LY.COS])
B=LY.meta_buildings(); ids=[b['id'] for b in B]
C=np.array([w2p(b['x'],b['z']) for b in B])
d=np.linalg.norm(pts[:,None,:]-C[None,:,:],axis=2)
lab=np.argmin(d,axis=1); dmin=d[np.arange(len(pts)),lab]
tot=[]
for k,i in enumerate(ids):
    m=(lab==k)&(dmin<58)
    if m.sum()<200: print('%-4s 太少'%i); continue
    hull=cv2.convexHull(pts[m].astype(np.int32).reshape(-1,1,2))
    (cx,cy),_,_=cv2.minAreaRect(hull)
    fl=[b['floors'] for b in B if b['id']==i][0]
    tx,ty=cx+2.0*fl+LY.ISO_CX, cy+3.0*fl+LY.ISO_CY
    dx,dy=tx-C[k][0], ty-C[k][1]; tot.append((dx,dy))
    print('%-4s 应移到 (%6.1f,%6.1f) 现(%6.1f,%6.1f)  差 %+5.1f %+5.1f'%(i,tx,ty,C[k][0],C[k][1],dx,dy))
t=np.array(tot); print('平均差 %+5.1f %+5.1f  中位 %+5.1f %+5.1f'%(t[:,0].mean(),t[:,1].mean(),np.median(t[:,0]),np.median(t[:,1])))
