"""Live SVG overlays matching MAD LAB's Series pulse rings.
Levels are percentages, phases in [0,1). Order LT, RT, LM, RM.
"""
from pathlib import Path
import math
ROOT=Path(__file__).parent
MAP={
 'xbox':('Xbox_Series.svg',[(450,450,40),(1550,450,40),(330,1310,65),(1670,1310,65)]),
 'steam':('Steam_Controller.svg',[(355,75,24),(877,75,24),(265,480,36),(967,480,36)]),
 'deck':('Steam_Deck.svg',[(380,231,28),(1668,231,28),(325,630,38),(1723,630,38)]),
 'ds4':('DualShock4_Reference_Trace.svg',[(310,320,35),(1190,320,35),(170,970,60),(1330,970,60)]),
 'dualsense':('DualSense_Front_Trace.svg',[(170,28,22),(724,28,22),(52,385,28),(842,385,28)]),
}
def advance(phase,levels,dt):
 return [(p+max(0,dt)*(.5+3.1*max(0,min(100,v))/100))%1 if v else 0
         for p,v in zip(phase,levels)]
def render(model,levels=(0,0,0,0),phase=(0,0,0,0),t=0):
 name,points=MAP[model]
 base=(ROOT/name).read_text(encoding='utf8')
 layers=[]
 for i,(x,y,rad) in enumerate(points):
  v=max(0,min(100,levels[i]))
  if not v:continue
  layers.append(f'<g id="pulse-{i}" pointer-events="none">')
  for j in range(3):
   p=(phase[i]+j/3)%1
   layers.append(f'<circle cx="{x}" cy="{y}" r="{6+p*rad:.2f}" fill="none" stroke="#ef454b" stroke-width="1.7" opacity="{v/100*(1-p)*.95:.3f}"/>')
  layers.append('</g>')
 # Rotate the artwork and rings together, using the same two motor frequencies
 # and amplitude scaling as the Series visualizer.
 cx=(points[2][0]+points[3][0])/2
 cy=(points[2][1]+points[3][1])/2
 angle=math.sin(t*42)*levels[2]/100*.8+math.sin(t*78)*levels[3]/100*.55
 start=base.index('</defs>')+len('</defs>') if '</defs>' in base else base.index('>')+1
 end=base.rindex('</svg>')
 return (base[:start]+f'<g transform="rotate({angle:.3f} {cx} {cy})">'
         +base[start:end]+''.join(layers)+'</g></svg>')
if __name__=='__main__':
 for model in MAP:
  (ROOT/(model+'_pulse_preview.svg')).write_text(render(model,(65,65,65,65),(.1,.3,.5,.7)),encoding='utf8')
