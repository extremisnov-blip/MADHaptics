"""Locked vector reconstruction approved 2026-11-29, 967 x 522. Motor order LT RT LM RM."""
import math
DEFS='''<defs>
<linearGradient id="bg" x2="0" y2="1"><stop stop-color="#17191b"/><stop offset="1" stop-color="#141618"/></linearGradient>
<linearGradient id="shell" x1="0" y1="0" x2=".13" y2="1"><stop stop-color="#44494f"/><stop offset=".26" stop-color="#35393e"/><stop offset=".72" stop-color="#24272b"/><stop offset="1" stop-color="#191b1e"/></linearGradient>
<linearGradient id="shoulder" x2="0" y2="1"><stop stop-color="#42464b"/><stop offset="1" stop-color="#272b30"/></linearGradient>
<linearGradient id="button" x2="0" y2="1"><stop stop-color="#30363a"/><stop offset="1" stop-color="#15181a"/></linearGradient>
<linearGradient id="trigger" x2="1" y2="1"><stop stop-color="#50565b"/><stop offset=".48" stop-color="#34383c"/><stop offset="1" stop-color="#22262a"/></linearGradient>
<radialGradient id="stick"><stop stop-color="#44494e"/><stop offset=".65" stop-color="#34383c"/><stop offset=".86" stop-color="#2c3034"/><stop offset="1" stop-color="#151719"/></radialGradient></defs>'''
# Explicit geometry instead of SVG pattern/use to ensure Qt SVG compatibility.
GRID=''.join(f'<path d="M{x} 66V514" stroke="#fff" opacity=".033"/>' for x in range(40,941,23))+''.join(f'<path d="M17 {y}H940" stroke="#fff" opacity=".033"/>' for y in range(88,515,23))
HOUSING='''<path d="M54 177 H138 Q168 177 168 207 V295 L145 347 H58 L52 308Z" fill="#24282c" stroke="#515960" stroke-width="1.5"/>
<path d="M65 199H138Q155 199 155 217V283L134 330H69" fill="none" stroke="#7a838b" stroke-width="1.1" stroke-dasharray="3 6" opacity=".75"/>
<path d="M65 236Q52 273 65 304M72 238Q61 273 73 306" fill="none" stroke="#87929b" stroke-width="1.1" stroke-dasharray="3 5" opacity=".7"/>
<path d="M79 191Q104 181 129 191L132 209H78Z" fill="url(#shoulder)" stroke="#656d75" stroke-width="1.2"/>
<path d="M83 215Q110 205 137 216V232Q110 226 83 235Z" fill="#42484e" stroke="#777f86" stroke-width="1.2"/>
<path d="M86 219Q109 212 134 219" fill="none" stroke="#7f888e" opacity=".65"/>'''
PADDLE='''<path d="M91 238Q112 230 125 246Q148 271 136 303Q131 316 117 321L89 307Q79 303 84 288Q95 263 91 238Z" fill="url(#trigger)" stroke="#858e95" stroke-width="1.4"/>
<path d="M97 245Q117 240 126 254Q142 279 130 301Q124 313 115 315L92 303Q86 299 92 284Z" fill="#34393e" fill-opacity=".45" stroke="#60686f" stroke-width=".8"/><circle cx="95" cy="238" r="4.4" fill="#9ba3aa" stroke="#202427"/>'''
# fine dot texture clipped geometrically by approximate paddle interior
PADDLE+=''.join(f'<circle cx="{x}" cy="{y}" r=".45" fill="#969da5" opacity=".28"/>' for y in range(250,311,4) for x in range(92,135,4) if ((x-114)/21)**2+((y-278)/34)**2<.88)
ANALOG='''<circle r="36" fill="#181b1e" stroke="#70777e" stroke-width="1.5"/><circle r="29" fill="#101315" stroke="#555b61" stroke-width="1.3"/><circle r="24" fill="url(#stick)" stroke="#60666c" stroke-width="1.2"/><circle r="22" fill="none" stroke="#7c848b" opacity=".5" stroke-width="2.1" stroke-dasharray="1.1 2.1"/>'''
BODY='''<path d="M299 163Q331 115 386 118L402 131H558L572 118Q628 115 659 163L645 176H313Z" fill="url(#shoulder)" stroke="#656b72" stroke-width="1.6"/>
<path d="M479 135H378Q320 135 300 160C277 209 260 273 244 331C231 379 226 404 233 426Q243 451 278 464C304 456 329 424 351 398Q367 378 379 372Q392 366 420 366H538Q566 366 579 372Q591 378 607 398C629 424 654 456 680 464Q715 451 725 426C732 404 727 379 714 331C698 273 681 209 658 160Q638 135 580 135Z" fill="url(#shell)" stroke="#737a81" stroke-width="1.8"/>
<path d="M304 154Q327 129 384 129H574Q630 129 654 154" fill="none" stroke="#899097" opacity=".55" stroke-width="1.7"/>
<path d="M278 464L345 379M680 464L613 379" fill="none" stroke="#15181b" stroke-width="2.7"/>
<circle cx="479" cy="163" r="20.3" fill="#d4dadd" stroke="#15191c" stroke-width="2.3"/>
<path d="M467 149Q474 151 479 156Q484 151 491 149Q486 155 482 159Q493 169 494 176Q489 171 479 162Q469 171 464 176Q465 168 476 159Q472 155 467 149Z" fill="#33383d"/>
<circle cx="414" cy="295" r="41" fill="#181c20" stroke="#717981" stroke-width="1.5"/><circle cx="414" cy="295" r="37" fill="#383d42" stroke="#899197" stroke-width="1"/>
<path d="M403 258H425L440 270V282L451 284V306L440 319L425 332H403L389 319L377 306V284L389 270Z" fill="#42474c" stroke="#15191c" stroke-width="1.6"/>
<path d="M403 258H425V283H403ZM403 307H425V332H403ZM377 284H403V306H377ZM425 284H451V306H425Z" fill="#494f55" stroke="#202428" stroke-width="1.1"/>
<path d="M403 283L389 270M425 283L440 270M403 307L389 319M425 307L440 319" stroke="#111517" stroke-width="1.8"/><rect x="403" y="283" width="22" height="24" fill="#2d3237"/>
<g fill="url(#button)" stroke="#15191c" stroke-width="1.4"><circle cx="443" cy="213" r="11.5"/><circle cx="515" cy="213" r="11.5"/><rect x="464" y="233" width="30" height="17" rx="8.5"/></g>
<g fill="none" stroke="#b7bec4" stroke-width="1.1"><rect x="437" y="208" width="7" height="6" rx=".5"/><rect x="441" y="211" width="7" height="6" rx=".5"/><path d="M510 209H520M510 213H520M510 217H520M474 239V245H485V239M479.5 242V235M476.5 238L479.5 235L482.5 238"/></g>'''
# Subtle grip stippling contained within the original approved grip shapes.
for mirror in (False,True):
    dots=[]
    for y in range(355,455,4):
        for x in range(235,346,4):
            if x>max(235,247-(y-350)*.18) and x<345-(y-379)*.78 and ((x-270)/44)**2+((y-407)/55)**2<1:
                dots.append(f'<circle cx="{958-x if mirror else x}" cy="{y}" r=".40" fill="#969da5" opacity=".10"/>')
    BODY+=''.join(dots)
BODY+=f'<g transform="translate(351 215)">{ANALOG}</g><g transform="translate(545 289)">{ANALOG}</g>'
for x,y,l,c in [(608,181,'Y','#e4c04b'),(574,215,'X','#76bce8'),(642,215,'B','#e26e74'),(608,249,'A','#8dcc89')]:
    BODY+=f'<circle cx="{x}" cy="{y}" r="17.3" fill="url(#button)" stroke="#656d75" stroke-width="1.2"/><text x="{x}" y="{y+6}" text-anchor="middle" font-weight="bold" font-size="19" fill="{c}">{l}</text>'
HEADER='''<text x="16" y="22" font-size="21" letter-spacing="3" font-weight="bold" fill="#ced0d3"><tspan fill="#ef9146">HF</tspan>-MDK</text><text x="16" y="43" font-size="11" letter-spacing="2.1" fill="#9aa2aa">HAPTIC VISUALIZATION / DEMO LAB</text>
<rect x="823" y="3" width="118" height="27" rx="4" fill="#141618" stroke="#604c3c"/><text x="882" y="20" fill="#ff9c48" font-size="11" text-anchor="middle">VECTOR CONCEPT</text>
<rect x="16" y="65" width="925" height="450" rx="8" fill="url(#bg)" stroke="#30353a" stroke-width="1.2"/>'''
def text(x,y,s,size=11,color='#9ca5af',anchor='middle',bold=False):return f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}" font-weight="{"bold" if bold else "normal"}">{s}</text>'
def svg(v=(0,0,0,0),pressure=(0,0),phase=(0,0,0,0),t=0,input_state=None):
    # All artwork stays in the original approved coordinate system.
    state=input_state or {}; btns=state.get('buttons',{})
    if input_state is not None: pressure=(state.get('lt',0),state.get('rt',0))
    def rings(i,x,y,rad):
        return ''.join(f'<circle cx="{x}" cy="{y}" r="{6+((phase[i]+j/3)%1)*rad:.2f}" fill="none" stroke="#ef454b" stroke-width="1.7" opacity="{v[i]/100*(1-(phase[i]+j/3)%1)*.95:.3f}"/>' for j in range(3)) if v[i] else ''
    a=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 90 958 400" width="958" height="400" font-family="Segoe UI,Arial,sans-serif">',DEFS]
    for i,cx in enumerate((111,847)):
        sign=1 if i==0 else -1; px=95 if i==0 else 863; pp=(pressure[i] or 0)*100/255;name='LT' if i==0 else 'RT';mirror='' if i==0 else 'translate(958 0) scale(-1 1)'
        a.extend([f'<rect x="{cx-83}" y="146" width="166" height="270" rx="12" fill="#191c1f" stroke="#373d43"/>',f'<g transform="{mirror}">{HOUSING}</g>',text(105 if i==0 else 853,204,'LB' if i==0 else 'RB',13,'#c1c6cb',bold=True),f'<g transform="rotate({-sign*pp*.20+math.sin(t*(80+7*i))*v[i]*.018:.3f} {px} 238)"><g transform="{mirror}">{PADDLE}</g>',text(cx,280,name,23,'#d0d4d8',bold=True),rings(i,cx,280,33),'</g>',f'<rect x="{cx-57}" y="392" width="113" height="6" rx="3" fill="#363b3f"/><rect x="{cx-57}" y="392" width="{113*pp/100:.2f}" height="6" rx="3" fill="#ef454b"/>'])
        if btns.get('lb' if i==0 else 'rb'):a.append(f'<rect x="{(105 if i==0 else 853)-26}" y="188" width="52" height="21" rx="5" fill="none" stroke="#ef454b" stroke-width="2"/>')
    a.extend([f'<g transform="rotate({math.sin(t*42)*v[2]/100*.8:.3f} 282 421) rotate({math.sin(t*78)*v[3]/100*.55:.3f} 676 421)">',BODY,rings(2,282,421,47),rings(3,676,421,47)])
    for key,x,y,r in [('y',608,181,17),('x',574,215,17),('b',642,215,17),('a',608,249,17),('back',443,213,11),('start',515,213,11),('ls',351,215,29),('rs',545,289,29)]:
        if btns.get(key):a.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#ef454b" fill-opacity=".22" stroke="#ef454b" stroke-width="2"/>')
    for key,x,y,w,h in [('dpad_up',403,258,22,25),('dpad_down',403,307,22,25),('dpad_left',377,284,26,22),('dpad_right',425,284,26,22)]:
        if btns.get(key):a.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#ef454b" opacity=".55"/>')
    for key,x,y in [('l',351,215),('r',545,289)]:
        dx,dy=state.get(key+'x',0),state.get(key+'y',0)
        if max(abs(dx),abs(dy))>.08:a.append(f'<circle cx="{x+dx*13:.2f}" cy="{y-dy*13:.2f}" r="6" fill="#ef454b"/>')
    a.append('</g></svg>');return ''.join(a)
