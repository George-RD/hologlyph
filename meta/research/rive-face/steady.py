"""Is the picture steady? Usage: steady.py <frames of run.sh at 576x640> [out.npy]
Matches patches of the face between frames to a fraction of a pixel, and reports
how much the movement changes from one frame to the next. Needs OpenCV."""
import sys, glob, numpy as np, cv2
P={'forehead':(230,80,110,90),'nose':(250,190,70,80),'cheekL':(150,250,80,90),'cheekR':(350,250,80,90),'chin':(240,430,100,50),'neck':(240,540,110,80)}
fs=sorted(glob.glob(sys.argv[1]+'/*.png')); prev=None; out=[]
for f in fs:
    g=cv2.imread(f,0).astype(np.float32); row=[]
    if prev is not None:
        for x,y,w,h in P.values():
            a=prev[y:y+h,x:x+w]; b=g[y:y+h,x:x+w]; win=cv2.createHanningWindow((w,h),cv2.CV_32F); (dx,dy),r=cv2.phaseCorrelate(a,b,win)
            row+= [dx,dy,r]
        out.append(row)
    prev=g
a=np.array(out).reshape(len(out),-1,3)
for i,k in enumerate(P):
    v=a[:,i,:2]; j=np.linalg.norm(np.diff(v,axis=0),axis=1); print(f'{k:9} moves {np.linalg.norm(v,axis=1).mean():.2f} px a frame, changing by {j.mean():.2f}, at worst {j.max():.2f}')
if len(sys.argv)>2: np.save(sys.argv[2],a)
