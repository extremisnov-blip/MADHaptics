import time,random
ZERO=(0,0,0,0)
def snap(t,tear):
    # Arbiter 2.5 limb final, LT RT LM RM. Compress and front-load the tear.
    if tear:t*=850/500
    if t<35:return (80 if tear else 55,0,0,0)
    if t<70:return (0,95 if tear else 75,0,0)
    if t<115:
        v=100*((t-70)/45)**(.6 if tear else 1)
        return 100,100,v,v
    if t<145:
        v=100*(145-t)/30
        return v,v,100,100
    v=100*min(1,max(0,(850-t)/650))**(.72 if tear else 1.1)
    return 0,0,v,v
def crawl():
    # Fade via pulse density so 1 percent remains representable on Bluetooth.
    rng=random.Random(25);out=[];last=None
    while len(out)<3963:
        ch=rng.choice([i for i in range(4) if i!=last]);last=ch
        fade=max(0,(len(out)-3063)/900)
        out.extend([tuple(int(i==ch) for i in range(4))]*rng.randrange(16,31))
        out.extend([ZERO]*(rng.randrange(2,7)+round(80*fade**2)))
    return out[:3963]
bugs=crawl()
def frame(n,t):
    if n==1:
        for start in (2000,4600):
            a=t-start
            if 0<=a<600:return 'Scoop',(0,0,0,1+4*a/300 if a<300 else 5*(600-a)/300)
        for start,length in ((3500,800),(5400,700)):
            a=t-start
            if 0<=a<length:
                v=45 if a<150 else 30 if a<330 else 0 if a<420 else 38 if a<550 else 27
                return 'Chew' if v else 'Chew gap',(0,0,v,0)
        if 6330<=t<6430:return 'Discard',(0,3,0,0)
    if n==2:
        for start,length,bite in ((2650,1000,4550),(5450,550,6800)):
            a=t-start
            if 0<=a<length:return 'Tear',snap(a*500/length,True)
            b=t-bite
            if 0<=b<75:return 'Bite',(10,10,0,0)
            if 110<=b<170:return 'Bite',(6,6,0,0)
    if n==3 and 2470<=t<6433:
        return ('Crawl' if t<5533 else 'Fade'),bugs[t-2470]
    return 'Quiet',ZERO
CLIPS={'sk012_mmax_all_wi_interact_eat_canned_food':1,
       'sk012_mmax_fbf_wi_interact_eat_critter':2,
       'sk012_mmax_all_wi_interact_eat_maggots':3}
TIMING = {1: ('food_canned_ms', 'Canned food', 0),
          2: ('food_critter_ms', 'Critter', -200),
          3: ('food_maggots_ms', 'Maggots', -200)}

def offsets(values):
    return {n: values.get(key, default) for n,(key,_,default) in TIMING.items()}

class Food:
    def __init__(self):
        self.kind=0
        self.last=-1e9
        self.clock=0
        self.offsets=offsets({})
        self.plan=None
    def pose(self,k,c,t):
        if k not in CLIPS or not 0<=c<=10 or t<self.last:return
        n=CLIPS[k]
        if n==self.kind and t-self.last<.23 and c<self.clock and self.clock-c<.4:return
        self.kind,self.clock,self.last=n,c,t
    def sample(self,t):
        age=t-self.last
        if not self.kind or age<0:return ZERO
        if age>.22 and not (self.kind==3 and self.clock>=5.25 and age<1.2):
            self.kind=0
            return ZERO
        return shifted(self.kind,int((self.clock+age)*1000)-self.offsets[self.kind],self.plan)

PARTS={1:[('Scoop 1',2000,600),('Chew 1',3500,800),('Scoop 2',4600,600),
          ('Chew 2',5400,700),('Discard',6330,100)],
       2:[('Tear 1',2650,1000),('Bite 1',4550,170),('Tear 2',5450,550),('Bite 2',6800,170)]}
def partkey(title):return 'food_'+title.lower().replace(' ','_')+'_ms'
PART_DEFAULTS={partkey(title):0 for parts in PARTS.values() for title,_,_ in parts}
def schedule(values):
    return {kind:[(start+values.get(partkey(title),0),duration,start)
                  for title,start,duration in parts] for kind,parts in PARTS.items()}

def shifted(kind,t,plan):
    if not plan or kind==3:return frame(kind,t)[1]
    out=ZERO
    for when,duration,start in plan[kind]:
        if when<=t<when+duration:
            signal=frame(kind,start+(t-when))[1]
            out=tuple(map(max,out,signal))
    return out
