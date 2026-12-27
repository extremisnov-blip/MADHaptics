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
    if tear:
        v=100*max(0,(525-t)/380)**1.25
        return 0,0,v,v
    v=100*min(1,max(0,(850-t)/650))**(.72 if tear else 1.1)
    return 0,0,v,v
def crawl():
    # Fade via pulse density so 1 percent remains representable on Bluetooth.
    rng=random.Random(25);out=[];last=None
    while len(out)<3000:
        ch=rng.choice([i for i in range(4) if i!=last]);last=ch
        fade=max(0,(len(out)-2000)/1000)
        out.extend([tuple(int(i==ch) for i in range(4))]*rng.randrange(16,31))
        out.extend([ZERO]*(rng.randrange(2,7)+round(80*fade**2)))
    return out[:3000]
meal_bugs=crawl()
MEALS={
 'Canned food':[('Scoop 1',2200,2800),('Bite 1',3200,4000),('Scoop 2',4300,4900),('Bite 2',5200,5800),('Discard',6100,6200)],
 'Critter':[('Tear 1',2200,3000),('Bite 1',3500,4200),('Tear 2',4900,5350),('Bite 2',5500,6336)],
 'Maggots':[('Collect',1800,3800),('Fade',3800,4800)]}
def frame(n,t):
    meal=("","Canned food","Critter","Maggots")[n]
    for label,start,end in MEALS[meal]:
        if start<=t<end:
            p=(t-start)/(end-start)
            if label.startswith('Scoop'):v=(0,round(20*min(p,1-p)),0,0)
            elif label.startswith('Bite'):v=(0,0,3,0)
            elif label.startswith('Tear'):v=tuple(round(x) for x in snap(p*500,True))
            elif label=='Discard':v=(0,3,0,0)
            else:v=meal_bugs[int(t-1800)]
            return label,v
    return 'Quiet',ZERO

def rock_crawl():
    # Fade via pulse density so 1 percent remains representable on Bluetooth.
    rng=random.Random(25);out=[];last=None
    while len(out)<3963:
        ch=rng.choice([i for i in range(4) if i!=last]);last=ch
        fade=max(0,(len(out)-3063)/900)
        out.extend([tuple(int(i==ch) for i in range(4))]*rng.randrange(16,31))
        out.extend([ZERO]*(rng.randrange(2,7)+round(80*fade**2)))
    return out[:3963]
bugs=rock_crawl()
CLIPS={'sk012_mmax_all_wi_interact_eat_canned_food':1,
       'sk012_mmax_fbf_wi_interact_eat_critter':2,
       'sk012_mmax_all_wi_interact_eat_maggots':3}
TIMING = {1: ('food_canned_ms', 'Canned food', 0),
          2: ('food_critter_ms', 'Critter', 0),
          3: ('food_maggots_ms', 'Maggots', 0)}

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
        if age>.22 and not (self.kind==3 and self.clock>=4.0 and age<1.2):
            self.kind=0
            return ZERO
        return shifted(self.kind,int((self.clock+age)*1000+1e-6)-self.offsets[self.kind],self.plan)

PARTS={n:[(label.replace('Bite','Chew') if n==1 else label,start,end-start)
          for label,start,end in MEALS[name]] for n,name in ((1,'Canned food'),(2,'Critter'))}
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
