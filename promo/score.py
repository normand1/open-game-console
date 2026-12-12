import numpy as np,wave
R=44100
a=np.zeros((21*R,2))
rng=np.random.default_rng(8)
def play(b,d,mode,n=0,v=1,p=0):
 i=int(b*R/2);t=np.arange(min(int(d*R/2),len(a)-i))/R
 f=440*2**((n-69)/12);ph=f*t
 noise=rng.normal(size=t.size)
 if mode=='kick': y=np.sin(6.283*(49*t-4*np.exp(-45*t)))*np.exp(-10*t)
 if mode=='hat': y=np.diff(noise,prepend=0)*np.exp(-55*t)
 if mode=='sn': y=(noise*.55+np.sin(1150*t)*.6)*np.exp(-17*t)
 if mode=='bass': y=(np.sin(6.283*ph)+.36*np.sin(12.566*ph)+.2*np.sign(np.sin(6.283*ph)))*np.exp(-3*t)
 if mode=='lead': y=(np.where(ph%1<.26,1.,-1.)+.32*np.sin(12.566*ph))*np.exp(-6*t)
 if mode=='pad': y=(np.sin(6.283*ph)+np.sin(6.30*ph))*.5*(1-np.exp(-8*t))
 if mode=='sweep': y=(noise*.25+np.sin(6.283*(100*t+750*t*t)))*t*2
 y*=v*np.minimum(1,t*600)*np.minimum(1,(t[-1]-t)*90)
 a[i:i+len(t)]+=y[:,None]*[1-p,1+p]
for b in range(0,40,4):
 root=[38,34,41,36,38,34,41,36,38,38][b//4]
 for j,h in enumerate([12,15 if root==38 else 16,19,26]):
  play(b,3.9,'pad',root+h,.078,(-1)**j*.45)
 for j in range(8):
  k=b+j/2
  if k>=37:continue
  if j%2==0 and (k<6 or k>=12 or j==0):play(k,.82,'kick',v=.74)
  if j in (2,6):play(k,.5,'sn',v=.32)
  play(k,.24,'hat',v=.048 if j%2 else .018,p=.25*(-1)**j)
  if j in (0,1,3,4,6,7):play(k,.46,'bass',root+(12 if j in (3,7) else 0),.32)
  if k<6 or k>=24:
   m=[74,77,81,84,81,77,72,69][j]+(0 if b%8==0 else -2)
   play(k,.43,'lead',m,.112,-.2);play(k+.75,.39,'lead',m,.04,.45)
for k in (5,11,19,23,27,31,35):play(k,1,'sweep',v=.13)
for k in (10,15,20,24,28,36):
 for j,m in enumerate([74,81,86]):play(k+.14*j,.8,'lead',m,.15)
play(36,2,'kick',v=.95)
a[-R:]*=np.linspace(1,0,R)[:,None]
with wave.open('public/drive.wav','w') as out:
 out.setparams((2,2,R,0,'NONE',''));out.writeframes((np.tanh(a*1.22)*30000).astype('<i2').tobytes())
