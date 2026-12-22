"""Builds logo-2048.png and wordmark.png (pip install opencv-python-headless numpy).
Logo: the real icon, enlarged and freed of pixel steps. Shape and colours are unchanged.
Wordmark: '-Insight' shaded with the logo's glossy neon material. Needs mask.png from render.js."""
import cv2, numpy as np
i=cv2.imread('../../icons/regular/icon-512.png')
b=cv2.resize(i,None,fx=4,fy=4,interpolation=cv2.INTER_CUBIC)
for _ in range(3): b=cv2.bilateralFilter(b,17,38,9)
y0,y1,x0,x1=640,1380,800,1250            # keyhole only: remove stair-steps
k=b[y0:y1,x0:x1].copy()
for _ in range(6): k=cv2.medianBlur(k,21)
k=cv2.GaussianBlur(k,(0,0),5)
m=np.zeros(k.shape[:2],np.float32); m[40:-40,40:-40]=1; m=cv2.GaussianBlur(m,(0,0),14)[...,None]
b[y0:y1,x0:x1]=(k*m+b[y0:y1,x0:x1]*(1-m)).astype(np.uint8)
cv2.imwrite('logo-2048.png',b)

a=cv2.imread('mask.png',0).astype(np.float32)/255
d=cv2.distanceTransform((a>.5).astype(np.uint8),cv2.DIST_L2,5)
R=d.max(); t=np.clip(d/R,0,1)
h=cv2.GaussianBlur(np.sqrt(np.clip(1-(1-t)**2,0,1))*R,(0,0),9)   # rounded profile
gy,gx=np.gradient(h); nz=1/np.sqrt(gx**2+gy**2+1); nx,ny=-gx*nz,-gy*nz
light=np.clip(nx*-.45+ny*-.75+nz*.48,0,1); low=np.clip(nx*.4+ny*.8+nz*.3,0,1)
H,W=a.shape; yy,xx=np.mgrid[0:H,0:W]
sheen=.5+.5*np.sin(xx/W*21+yy/H*5)                               # soft reflections along the word
def c(s): return np.array([int(s[j:j+2],16) for j in(1,3,5)],np.float32)
def mix(p,q,w): return p*(1-w[...,None])+q*w[...,None]
deep,mag,hot,white=c('#7a004c'),c('#e6008f'),c('#ff3dbb'),c('#ffe3f4')
col=mix(np.broadcast_to(mag,(H,W,3)),deep,np.clip((t-.12)/.6,0,1)*(.62+.38*sheen))
col=mix(col,hot,np.clip(light**4*.9,0,1)); col=mix(col,white,np.clip(light**14*.9,0,.85))
col=mix(col,hot,low**5*.7)
rim=np.exp(-((d-5)/3.6)**2)*(.6+.4*np.clip(-ny-nx+.3,0,1)); col=mix(col,white,np.clip(rim,0,1))
# glow
def g(s): return cv2.GaussianBlur(a,(0,0),s)
glow=np.clip(g(10)*.75+g(34)*.5+g(90)*.45,0,1)
al=a+(1-a)*glow*.9
rgb=(col*a[...,None]+c('#ff1493')*((1-a)*glow*.9)[...,None])/np.maximum(al,1e-4)[...,None]
cv2.imwrite('wordmark.png',np.dstack([np.clip(rgb[...,::-1],0,255),al*255]).astype(np.uint8))
