"""Do her lips move as a real speaker's do? Usage: against-real.py <mocha dir> <raw dir> <performance.wasm> [sentences]

Feeds the timed sounds of MOCHA-TIMIT sentences (one woman, British English, coils
glued to lips and teeth) to the real face.as, and compares her lips with the
speaker's in millimetres. Get fsew0_v1.1.tar.gz from https://data.cstr.ed.ac.uk/mocha/.
Its licence is research, educational and individual use only: measure with it, do
not ship it, and see the note in res.rive-face.md. The wasm is what perform.sh builds."""
import numpy as np, sys, glob, subprocess, json, os, tempfile
import scipy.signal as sg
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE+'/parts')
H={'p':'pp','b':'pp','m':'pp','f':'ff','v':'ff','th':'th','dh':'th','t':'dd','d':'dd','l':'nn','n':'nn','ng':'kk','k':'kk','g':'kk','h':'ih','s':'ss','z':'ss','sh':'ch','zh':'ch','ch':'ch','jh':'ch','r':'rr','w':'ou','y':'ee',
'aa':'aa','a':'aa','uh':'aa','o':'oh','oo':'oh','ou':'oh','ow':'aa','oi':'oh','ai':'aa','e':'ee','ei':'ee','i':'ih','ii':'ee','iy':'ee','i@':'ih','u':'ou','uu':'ou','@':'ih','@@':'rr','eir':'ee','e@':'ee'}
A={'pp':1,'ff':.9,'th':.65,'dd':.5,'nn':.5,'kk':.5,'ss':.6,'ch':.7,'rr':.6,'aa':.55,'ee':.55,'ih':.42,'oh':.57,'ou':.7}
VIS='sil aa ee ih oh ou pp ff th dd kk ch ss nn rr'.split(); FPS=60
def ema(f):
    b=open(f,'rb').read(); i=b.index(b'EST_Header_End')+15; h=b[:i].decode('latin1'); n=int(h.split('NumFrames')[1].split()[0]); ch=[l.split()[1] for l in h.split('\n') if l.startswith('Channel_')]
    d=np.frombuffer(b[i:],'<f4')[:n*22].reshape(n,22); return d[:,0],{c:d[:,2+k]/100 for k,c in enumerate(ch) if c!='****'}
def labs(f): return [(float(a),float(b),c) for a,b,c in (l.split() for l in open(f) if len(l.split())==3)]
def energy(f):
    b=open(f,'rb').read(); x=np.frombuffer(b[1024:],'<i2').astype(float); k=16000//FPS; x=x[:len(x)//k*k].reshape(-1,k); x=x-x.mean(); e=np.sqrt((x**2).mean(1)); return np.convolve(e,[.25,.5,.25],'same')
if __name__=='__main__':
    data,raw,wasm=sys.argv[1:4]; N=int(sys.argv[4]) if len(sys.argv)>4 else 60; tmp=tempfile.mkdtemp()
    files=sorted(glob.glob(data+'/*.ema'))[::460//N][:N]
    T=[];R=[];P=[]
    for f in files:
        t,c=ema(f); L=labs(f[:-3]+'lab'); e=energy(f[:-3]+'wav'); n=min(len(e),int(t[-1]*FPS)); ft=np.arange(n)/FPS
        tr=np.zeros((n,16),'f4'); ph=np.full(n,'sil',object)
        for a,b,p in L:
            if p in H:
                a0,a1=a-.045,b-.035; s=.028; box=1/(1+np.exp(-(ft-a0)/s*1.7))/(1+np.exp((ft-a1)/s*1.7)); k=VIS.index(H[p]); tr[:,k]=np.maximum(tr[:,k],A[H[p]]*box); ph[(ft>=a)&(ft<b)]=p
        lips=np.clip(tr[:,6:7]*1.3,0,1); tr[:,1:6]*=1-lips*.85; tr[:,15]=np.clip(e[:n]/np.percentile(e,99),0,1)
        sos=sg.butter(4,20,fs=500,output='sos'); r={}
        for k in('li','ul','ll'):
            for ax in'xy': y=sg.sosfiltfilt(sos,np.nan_to_num(c[f'{k}_{ax}']-c[f'ui_{ax}'])); r[k+ax]=np.interp(ft,t,y)
        T.append(tr);R.append(np.stack([r[k] for k in('lix','liy','ulx','uly','llx','lly')],1));P.append(ph)
    tr=np.concatenate(T); tr.astype('<f4').tofile(tmp+'/t.bin'); json.dump([[0,{'mood':'calm'}],[len(tr)/60,{}]],open(tmp+'/s.json','w'))
    subprocess.run(['node',HERE+'/parts/perform.mjs',wasm,tmp+'/t.bin',tmp+'/s.json',tmp+'/o.bin'],check=True)
    W=np.fromfile(tmp+'/o.bin','<f4').reshape(-1,39); R=np.concatenate(R)[:len(W)];P=np.concatenate(P)[:len(W)]
    b=np.fromfile(raw+'/skin.bin','<f4'); v,s=int(b[0]),int(b[2]); p=b[4:4+v*6].reshape(v,6); m=b[4+v*6:4+v*6+s*v*6].reshape(s,v,6)[:,:,:3]
    def near(y,z): return np.argmin(np.abs(p[:,0])*2+np.abs(p[:,1]-y)+np.abs(p[:,2]-z)+(np.linalg.norm(p[:,3:],axis=1)<.8))
    ul,ll=near(-.012,.293),near(-.052,.275); MM=338
    mv=lambda i:(W[:,:s]@m[:,i])*MM
    U,Lw=mv(ul),mv(ll); J=-.0894*W[:,0]*MM
    her=np.stack([-.0754*W[:,0]*MM,J,U[:,2],U[:,1],Lw[:,2],Lw[:,1]],1)
    ph=P.astype(str); h=her
    # millimetres, + is up / forward. EMA x grows backwards in this corpus: checked by ch/w protrusion
    ap=lambda a:a[:,3]-a[:,5]
    sp=ph!='sil'; Q={'opening':(ap(R),ap(h)),'jaw drop':(-R[:,1],-h[:,1]),'upper lip up':(R[:,3],h[:,3]),'lower lip up':(R[:,5],h[:,5]),'upper lip fwd':(-R[:,2],h[:,2]),'lower lip fwd':(-R[:,4],h[:,4])}
    cl=np.isin(ph,['p','b','m'])
    for k in Q:
        a,b=Q[k]; Q[k]=(a-np.median(a[cl]),b-np.median(b[cl]))
    print(f"{'mm from closed':15}{'real mean/spread':>18}{'her mean/spread':>18}{'match r':>9}{'lag ms':>8}")
    for k,(a,b) in Q.items():
        A,B=a[sp],b[sp]; best=max(range(-9,10),key=lambda g:np.corrcoef(np.roll(b,-g)[sp],a[sp])[0,1])
        print(f'{k:15}{A.mean():9.1f}/{A.std():.1f}{B.mean():14.1f}/{B.std():.1f}{np.corrcoef(np.roll(b,-best)[sp],a[sp])[0,1]:12.2f}{best*1000/60:8.0f}   speed {np.abs(np.diff(a)).mean()*60:.0f} v {np.abs(np.diff(b)).mean()*60:.0f} mm/s')
    print('\nby sound, middle of each: real/her'); print('     '+''.join(f'{k:>16}' for k in Q))
    for v in VIS[1:]:
        ks=[x for x in H if H[x]==v]; idx=[]; i=0
        while i<len(ph):
            j=i
            while j<len(ph) and ph[j]==ph[i]: j+=1
            if ph[i] in ks: idx.append((i+j)//2)
            i=j
        if idx: print(f'{v:4}{len(idx):4}'+''.join(f'{np.median(a[idx]):8.1f}/{np.median(b[idx]):5.1f}  ' for a,b in Q.values()))
