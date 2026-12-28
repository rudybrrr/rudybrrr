"""Runs Rudy's own trained CIFAR-10 generator in numpy and walks its latent space in a closed loop.
Weights: github.com/rudybrrr/cifar10-gan-vs-vae, cloned next to this repo (or $GAN)."""
import h5py,numpy as np,os
from geo import N
HERE=os.path.dirname(os.path.abspath(__file__))
f=h5py.File((os.environ.get('GAN') or HERE+'/../../../cifar10-gan-vs-vae')+'/models/best_gan_generator.weights.h5');g=lambda n:f['layers/'+n][()]
E=g('embedding/vars/0');D=g('dense/vars/0');K=[g('conv2d_transpose'+s+'/vars/0') for s in('','_1','_2')];bias=g('conv2d_transpose_2/vars/1')
BN=[[g(f'batch_normalization{s}/vars/{i}') for i in range(4)] for s in('','_1','_2')]
bn=lambda x,b:b[0]*(x-b[2])/np.sqrt(b[3]+1e-3)+b[1]
lr=lambda x:np.where(x>0,x,.2*x)
def ct(x,k):
    n,h,w,c=x.shape;o=np.zeros((n,2*h+2,2*w+2,k.shape[2]),np.float32)
    for a in range(4):
        for b in range(4):o[:,a:a+2*h:2,b:b+2*w:2]+=x@k[a,b].T
    return o[:,1:-1,1:-1]
def gen(z,e):
    x=np.concatenate([z,e],1).astype(np.float32);x=lr(bn(x@D,BN[0])).reshape(-1,4,4,256)
    x=lr(bn(ct(x,K[0]),BN[1]));x=lr(bn(ct(x,K[1]),BN[2]));return np.tanh(ct(x,K[2])+bias)*.5+.5
KEYS=[(1,22),(1,7),(7,21),(8,9),(9,5),(7,20)]  # (class, latent) the walk visits
Z=np.random.default_rng(1).standard_normal((24,100))
def walk():
    k=len(KEYS);zs=[];es=[]
    for i in range(N):
        a=i*k//N;t=i*k/N-a;t=min(1,max(0,(t-.35)/.65));t=t*t*(3-2*t);(c0,s0),(c1,s1)=KEYS[a],KEYS[(a+1)%k];A,B=Z[s0],Z[s1]
        w=np.arccos(A@B/np.linalg.norm(A)/np.linalg.norm(B));zs.append((np.sin((1-t)*w)*A+np.sin(t*w)*B)/np.sin(w));es.append((1-t)*E[c0]+t*E[c1])
    return gen(np.array(zs),np.array(es))
if __name__=='__main__':np.save(HERE+'/.dream.npy',walk().astype(np.float32))
