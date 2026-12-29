"""Draw the paper figures in reading order from the offline recount.

SVG and PDF share coordinates. Units are points in PDF and viewBox units in
SVG. Captions and figure numbers belong to the manuscript. Dashes and marker
shapes distinguish paired series independently of their screen colors.
"""
from html import escape
import math
from pathlib import Path
import argparse
import sys

if __name__ == '__main__' and sys.flags.isolated:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from recount import BASE, recount, require

INK, SUB, GRID = '#111111', '#575B5F', '#D8DCE0'
BLUE, RED, WHITE = '#0072B2', '#C45200', '#FFFFFF'


def rgb(color):
    return ' '.join(f'{int(color[j:j+2],16)/255:.5f}' for j in (1,3,5))


# Widths in thousandths of an em for the printable ASCII used in plot labels.
def widths(upper, lower, extra):
    glyphs = dict(zip('ABCDEFGHIJKLMNOPQRSTUVWXYZ', upper))
    glyphs.update(zip('abcdefghijklmnopqrstuvwxyz', lower))
    glyphs.update(dict.fromkeys('0123456789', 556))
    glyphs.update(dict(zip(' .,:-+()[]%/', extra)))
    glyphs['@'] = 975 if upper[0] == 722 else 1015
    return glyphs


ADVANCE = (
    widths([667,667,722,722,667,611,778,722,278,500,667,556,833,722,778,667,778,722,667,611,722,667,944,667,667,611],
           [556,556,500,556,556,278,556,556,222,222,500,222,833,556,556,556,556,333,500,278,556,500,722,500,500,500],
           [278,278,278,278,333,584,333,333,278,278,889,278]),
    widths([722,722,722,722,667,611,778,722,278,556,722,611,833,722,778,667,778,722,667,611,722,667,944,667,667,611],
           [556,611,556,611,556,333,611,611,278,278,556,278,889,611,611,611,611,389,556,333,611,556,778,556,556,500],
           [278,278,278,333,333,584,333,333,333,333,889,278]),
)


def text_width(s, size, bold=False):
    return sum(ADVANCE[bold][c] for c in s) * size / 1000


class Page:
    """One coordinate system for text and vector geometry. Origin at top left."""
    width = 700

    def __init__(self, height, title, description):
        self.height = height
        self.ops, self.labels = [], []
        self.svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 700 {height}" '
                    f'width="700" height="{height}" role="img" aria-labelledby="title desc">',
                    f'<title id="title">{escape(title)}</title>'
                    f'<desc id="desc">{escape(description)}</desc>']
        self.box(0, 0, 700, height, WHITE)

    def box(self, x, y, w, h, color):
        require(0 <= x <= x+w <= self.width and 0 <= y <= y+h <= self.height, 'box bounds')
        self.svg.append(f'<rect x="{x:.3f}" y="{y:.3f}" width="{w:.3f}" height="{h:.3f}" fill="{color}"/>')
        self.ops.append(f'{rgb(color)} rg {x:.3f} {self.height-y-h:.3f} {w:.3f} {h:.3f} re f')

    def line(self, a, b, c, d, color=GRID, w=1, dash=''):
        require(0 <= min(a,c) and max(a,c) <= self.width and
                0 <= min(b,d) and max(b,d) <= self.height, 'line bounds')
        style = f' stroke-dasharray="{dash}"' if dash else ''
        self.svg.append(f'<path d="M{a:.3f} {b:.3f}L{c:.3f} {d:.3f}" '
                        f'stroke="{color}" stroke-width="{w}"{style}/>')
        self.ops.append(f'{rgb(color)} RG {w} w [{dash}] 0 d '
                        f'{a:.3f} {self.height-b:.3f} m {c:.3f} {self.height-d:.3f} l S')

    def marker(self, x, y, color=BLUE, shape='square', r=5.3):
        if shape == 'square':
            self.box(x-r, y-r, 2*r, 2*r, color)
            return
        if shape == 'cross':
            for t in (-1, 1):
                self.line(x-r,y-t*r,x+r,y+t*r,color,2.8)
            return
        if shape == 'triangle':
            offsets = [(0,-1.2), (1,.8), (-1,.8)]
        else:
            require(shape == 'diamond', 'unknown marker')
            offsets = [(0,-1.25),(1.25,0),(0,1.25),(-1.25,0)]
        xy = [(x+a*r,y+b*r) for a,b in offsets]
        require(all(0<=a<=self.width and 0<=b<=self.height for a,b in xy),'marker bounds')
        path = 'M'+'L'.join(f'{a:.3f} {b:.3f}' for a,b in xy)+'Z'
        self.svg.append(f'<path d="{path}" stroke="{color}" stroke-width="2.3" fill="{WHITE}"/>')
        pdf = ' '.join(f'{a:.3f} {self.height-b:.3f} '+('l' if k else 'm')
                       for k,(a,b) in enumerate(xy))
        self.ops.append(f'{rgb(color)} RG 1 1 1 rg 2.3 w [] 0 d {pdf} h B')

    def label(self, x, y, s, size=16, color=INK, bold=False, anchor='start', clear=False):
        s = str(s)
        width = text_width(s, size, bold)
        x -= width * {'start':0,'middle':.5,'end':1}[anchor]
        bounds = (x, y-size*.76, x+width, y+size*.21)
        require(0<=bounds[0] and bounds[2]<=self.width and
                0<=bounds[1] and bounds[3]<=self.height,'label outside page: '+s)
        for prior, name in self.labels:
            require(bounds[2]<=prior[0] or prior[2]<=bounds[0] or
                    bounds[3]<=prior[1] or prior[3]<=bounds[1], 'overlapping labels: '+name+', '+s)
        if clear:
            self.box(x-2, y-size*.79, width+4, size*1.02, WHITE)
        self.labels.append((bounds, s))
        self.svg.append(f'<text x="{x:.3f}" y="{y:.3f}" font-size="{size}" fill="{color}" '
                        f'font-family="Helvetica,Arial,sans-serif" font-weight="{700 if bold else 400}" '
                        f'font-kerning="none">{escape(s)}</text>')
        clean = s.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')
        self.ops.append(f'BT /F{2 if bold else 1} {size} Tf {rgb(color)} rg '
                        f'{x:.3f} {self.height-y:.3f} Td ({clean}) Tj ET')

    def metric(self, x, y, title, direction, *, stacked=False, bold=True, left=False):
        """Place the cue next to its metric. Arrows follow the actual plotted axis."""
        dx, dy = {'right': (1,0), 'left': (-1,0), 'up': (0,-1), 'down': (0,1)}[direction]
        cue = 'Higher is better' if direction in ('right','up') else 'Lower is better'
        cue_width = text_width(cue,15) + 22
        if stacked:
            self.label(x,y,title,17,INK,bold,'middle')
            x -= cue_width/2
            y += 21
        else:
            width = text_width(title,17,bold)
            if not left:
                x -= (width + 14 + cue_width)/2
            self.label(x,y,title,17,INK,bold)
            x += width + 14
        self.label(x if dx==1 else x+22,y,cue,15,SUB)
        # Draw vector arrows rather than relying on a viewer's Unicode font.
        cx, cy = x + (cue_width-8 if dx==1 else 8), y-5.2
        a, b = cx+7*dx, cy+7*dy
        self.line(cx-7*dx,cy-7*dy,a,b,SUB,1.5)
        for side in (-1,1):
            self.line(a+.4*dx,b+.4*dy,a-4.7*dx+side*4.5*dy,b-4.7*dy+side*4.5*dx,SUB,1.5)

    def files(self):
        content = ('\n'.join(self.ops)+'\n').encode('ascii')
        objects = [
            b'<< /Type /Catalog /Pages 2 0 R >>',
            b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
            (f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 700 {self.height}] '
             '/Resources << /Font << /F1 4 0 R /F2 5 0 R >> >> /Contents 6 0 R >>').encode(),
            b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
            b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>',
            f'<< /Length {len(content)} >>\nstream\n'.encode() + content + b'endstream']
        pdf = b'%PDF-1.4\n'
        xref = ['0000000000 65535 f ']
        for i, obj in enumerate(objects, 1):
            xref.append(f'{len(pdf):010} 00000 n ')
            pdf += f'{i} 0 obj\n'.encode() + obj + b'\nendobj\n'
        pdf += ('xref\n0 7\n'+'\n'.join(xref)+
                f'\ntrailer\n<< /Size 7 /Root 1 0 R >>\nstartxref\n{len(pdf)}\n%%EOF\n').encode()
        return {'pdf':pdf, 'svg':('\n'.join(self.svg)+'\n</svg>\n').encode()}


def mechanism(data):
    """One targeted MoE layer, with the forward path and the two state updates."""
    tau = format(data['system']['tau'], '.2f')
    p = Page(308, 'PlasticBypass at one decode step',
             'A joint feature of the hidden state and router weights drives the prediction '
             'matrix W and the confidence matrix P. A score of at least '+tau+' bypasses '
             'expert reads and decays P only. Otherwise the SSD experts supply the output '
             'and a learning signal for W and P. Dashed arrows show updates for future steps.')
    dark = '#30373D'
    muted = '#9CA8B0'

    def polygon(points, fill, stroke=None, thickness=1.4):
        require(all(0<=x<=p.width and 0<=y<=p.height for x,y in points),'diagram bounds')
        svg = 'M'+'L'.join(f'{x:.2f} {y:.2f}' for x,y in points)+'Z'
        edge = f' stroke="{stroke}" stroke-width="{thickness}"' if stroke else ''
        p.svg.append(f'<path d="{svg}" fill="{fill}"{edge}/>')
        path = ' '.join(f'{x:.2f} {p.height-y:.2f} '+('l' if i else 'm')
                        for i,(x,y) in enumerate(points))
        border = f'{rgb(stroke)} RG {thickness} w [] 0 d' if stroke else ''
        p.ops.append(f'{rgb(fill)} rg {border} {path} h '+('B' if stroke else 'f'))

    def arrow(points, color=dark, feedback=False):
        x,y = points[-1]
        a,b = points[-2]
        dx,dy = (x>a)-(x<a), (y>b)-(y<b)
        require(abs(dx)+abs(dy)==1,'orthogonal arrow')
        for start,end in zip(points,points[1:]):
            if end==points[-1]:
                end = (x-6*dx,y-6*dy)
            p.line(*start,*end,color,1.5 if feedback else 2.1,'5 4' if feedback else '')
        polygon([(x,y),(x-9*dx+4*dy,y-9*dy+4*dx),(x-9*dx-4*dy,y-9*dy-4*dx)],color)

    def vector(cx,cy,colors):
        for j,k in enumerate((2,0,3,1,2,3,0,1)):
            p.box(cx-39+10*j,cy-10,8,20,colors[k])

    def condition(cx,cy,high):
        color = BLUE if high else dark
        p.label(cx-34,cy,'s',16,color,True)
        # Draw the comparison sign as strokes in both backends.
        u = cx-16
        h = 4.3 if high else -4.3
        v = cy-6
        p.line(u-h,v-4,u+h,v,color,1.6)
        p.line(u+h,v,u-h,v+4,color,1.6)
        if high:
            p.line(u-4.5,v+7,u+4.5,v+7,color,1.5)
        p.label(cx-5,cy,tau,16,color,True)

    # Two input channels form a single joint key.
    grays = ('#D8DFE3','#AAB7C1','#667684','#394855')
    blues = ('#B8DEEE','#77B7D7','#338DBF',BLUE)
    p.label(58,89,'Hidden state',15,INK,True,'middle')
    vector(58,111,grays)
    for j,h in enumerate((12,0,6,20,0,0,11,4,0,9,18,6)):
        p.box(17+7*j,189-max(h,2),5,max(h,2),dark if h else GRID)
    p.label(58,210,'Router weights',15,INK,True,'middle')
    p.line(106,111,122,111,dark,1.8)
    p.line(106,178,122,178,dark,1.8)
    p.line(122,111,122,178,dark,1.8)
    arrow([(122,146),(150,146)])

    # Matrix symbols are schematic. Color denotes the fast path, not weight value.
    p.label(207,77,'Fast weights',17,INK,True,'middle')
    for left,name,tag,palette in ((155,'W','Predict',blues),(219,'P','Score s',grays)):
        p.label(left+21,104,name,16,INK,True,'middle')
        for i in range(5):
            for j in range(5):
                value = (i*3+j*j+2*j+i*j)%4 if name=='W' else max(0,3-abs(i-j))
                p.box(left+9*j,125+9*i,7,7,palette[value])
        p.label(left+21,189,tag,15,INK,False,'middle')
    arrow([(266,146),(281,146)])
    polygon([(283,146),(320,114),(357,146),(320,178)],WHITE,dark,1.8)
    p.label(320,151,'Gate',15,INK,True,'middle')

    # The bypass path never requests expert weights.
    condition(365,65,True)
    arrow([(320,113),(320,80),(427,80)],BLUE)
    p.label(479,57,'Use prediction',16,BLUE,True,'middle')
    vector(479,80,blues)
    p.label(479,111,'No SSD reads',15,BLUE,False,'middle')
    p.line(530,80,593,80,BLUE,2.1)
    p.line(593,79,593,146,BLUE,2.1)
    arrow([(479,40),(479,19),(207,19),(207,58)],BLUE,True)
    p.box(268,10,150,18,WHITE)
    p.label(343,24,'D1 decay on P only',15,BLUE,False,'middle')

    # The low-confidence branch reads only this layer's selected weights.
    condition(361,200,False)
    arrow([(320,179),(320,217),(405,217)])
    for j in range(3):
        top = 198+13*j
        p.box(410,top,44,11,dark)
        p.box(416,top+4,17,3,WHITE)
        p.box(445,top+4,3,3,WHITE)
    p.label(432,256,'SSD read',15,INK,True,'middle')
    arrow([(460,217),(492,217)])
    for i in range(2):
        for j in range(4):
            x,y = 497+17*j,198+21*i
            p.box(x,y,14,17,dark)
            for offset in (4,8,12):
                p.box(x+3,y+offset,8,1.2,WHITE)
    p.label(530,256,'8 experts',15,INK,True,'middle')
    p.line(567,217,593,217,dark,2.1)
    p.line(593,218,593,146,dark,2.1)
    arrow([(530,265),(530,287),(207,287),(207,201)],SUB,True)
    p.box(279,278,178,18,WHITE)
    p.label(368,292,'RLS update of W and P',15,SUB,False,'middle')

    # The alternatives supply exactly one aggregate output to the residual stream.
    p.box(590,143,6,6,dark)
    arrow([(593,146),(611,146)])
    vector(654,146,grays)
    p.label(654,179,'MoE output',15,INK,True,'middle')
    return p


def intervals(data):
    p = Page(252, 'Throughput at equal memory',
             'D1 versus each control in six paired blocks. The bars show 95% intervals. '
             'Short ticks underneath each estimate show individual block gains.')
    x = lambda v: 148+36*v
    p.label(6,22,'Control',17,bold=True)
    p.metric(328,22,'D1 throughput gain (%)','right')
    p.label(688,22,'Gain [95% CI]',17,bold=True,anchor='end')
    for i in range(0,11,2):
        p.line(x(i),37,x(i),210,GRID if i else SUB)
        p.label(x(i),231,i,16,SUB,anchor='middle')
    p.line(x(0),210,x(10),210,SUB)
    for i,(arm,tag) in enumerate([('A','SSD Oracle'),('S','Static cache'),('L','Dynamic LFU')]):
        y = 55+57*i
        t = data['test']['rate'][arm]
        p.label(6,y+9,tag,17)
        # Keep the six effects visible even when nearly equal, without moving x.
        lanes = []
        for change in sorted(t['log']):
            u = x(100*math.expm1(change))
            lane = next((j for j,end in enumerate(lanes) if u > end+3),len(lanes))
            if lane == len(lanes):
                lanes.append(u)
            lanes[lane] = u
            p.line(u,y+11+10*lane,u,y+19+10*lane,SUB,2)
        p.line(x(t['low']),y,x(t['high']),y,BLUE,2.8)
        for edge in ['low','high']:
            p.line(x(t[edge]),y-6,x(t[edge]),y+6,BLUE,2)
        p.marker(x(t['change']),y)
        p.label(688,y+9,f"{t['change']:+.2f} [{t['low']:.2f}, {t['high']:.2f}]",17,anchor='end')
    return p


def public(data):
    p = Page(263,'Throughput before and after the first 100 decode steps',
             'Two aligned panels show percentage changes in D1 throughput relative to Oracle. '
             'Both public streams slow down at first and speed up after the first 100 steps.')
    rows = [('cold','First 100'),('warm','After 100'),('speed','All steps')]
    for i,(_,name) in enumerate(rows):
        p.label(6,65+i*58,name,17,bold=i==2)
    for j,(g,title) in enumerate([('HE','(a) HumanEval+'),('GS','(b) GSM8K')]):
        x = lambda v: 158+301*j+4.32*v
        d = data[g]['D']
        p.label(x(20),22,title,18,bold=True,anchor='middle')
        for tick in range(-10,51,10):
            p.line(x(tick),36,x(tick),205,GRID if tick else INK,1 if tick else 1.4)
            p.label(x(tick),226,tick,15,SUB,anchor='middle')
        p.line(x(-10),205,x(50),205,SUB)
        for i,(key,_) in enumerate(rows):
            y = 59+58*i
            v = d[key]
            p.box(x(min(v,0)),y-15,abs(x(v)-x(0)),30,RED if v<0 else BLUE)
            inside = v > 20
            p.label(x(v)-9 if inside else x(0)+9,y+5.6,f'{v:+.2f}%',16,
                    WHITE if inside else INK,True,'end' if inside else 'start',clear=not inside)
    p.metric(394,256,'D1 throughput change relative to Oracle (%)','right',bold=False)
    return p


def decay(data):
    p = Page(325,'Decay and throughput at 32 layers',
             'One code stream and eight code audits per rule. No decay has the highest rate. '
             'Strong isotropic decay has the lowest mean forward KL.')
    x = lambda v: 76+(v-.85)*2890
    y = lambda v: 258-v*2675
    p.metric(12,23,'Mean forward KL (nats)','down',left=True)
    for tick in range(0,9,2):
        level = y(tick/100)
        p.line(76,level,654,level,GRID if tick else SUB)
        p.label(65,level+5,f'{tick/100:.2f}',16,SUB,anchor='end')
    for tick in range(85,106,5):
        a = x(tick/100)
        p.line(a,258,a,264,SUB)
        p.label(a,283,f'{tick/100:.2f}',16,SUB,anchor='middle')
    p.line(76,y(.08),76,258,SUB)
    p.metric(365,316,'Code throughput (tok/s)','right',bold=False)
    variants = [('N','No decay',INK,'cross',-15,'end'),
                ('W','Isotropic (0.0005)',SUB,'diamond',-16,'end'),
                ('I','Isotropic (0.005)',SUB,'triangle',16,'start'),
                ('D','D1',BLUE,'square',15,'start')]
    for code,tag,color,shape,dx,anchor in variants:
        a = x(data['common']['code'][code]['rate'])
        b = y(data['p3']['code'][code]['kl'])
        p.marker(a,b,color,shape,6)
        p.label(a+dx,b+6,tag,17,BLUE if code=='D' else INK,code=='D',anchor,clear=True)
    return p


def depth(data):
    p = Page(366,'Distribution drift and functional quality by depth',
             'D1 and Zero@C at 32, 40 and 48 layers. KL uses fixed-prefix Replay. '
             'Pass counts use free generation. D1 crosses the KL limit at 48 layers.')
    for j,title in enumerate(['(a) Mean forward KL (nats)','(b) Passed code tasks (of 36)']):
        left = 65+342*j
        right = left+268
        x = lambda i: left+27+107*i
        y = (lambda v: 272-v*1600) if not j else (lambda v: 272-(v-30)*32)
        p.metric(x(1),22,title,'up' if j else 'down',stacked=True)
        for v in (range(30,37,2) if j else [i/1000 for i in range(0,126,25)]):
            p.line(left,y(v),right,y(v),SUB if y(v)==272 else GRID)
            p.label(left-10,y(v)+5,str(v) if j else f'{v:.3f}',16,SUB,anchor='end')
        p.line(left,64,left,272,SUB)
        if not j:
            p.line(left,y(.05),right,y(.05),INK,1.6,'2 4')
        for i,layers in enumerate((32,40,48)):
            p.line(x(i),272,x(i),277,SUB)
            p.label(x(i),296,layers,16,SUB,anchor='middle')
        p.label(x(1),323,'Target layers',17,anchor='middle')
        for a in range(2):
            color,shape,dash = (RED,'diamond','8 5') if a else (BLUE,'square','')
            method = ('F' if j else 'R') if a else 'D'
            points = []
            for i,n in enumerate(['','40','48']):
                val = (data['common']['code'][method+n]['passed'] if j
                       else data['p3']['code'][method+n]['kl'])
                points.append((x(i),y(val)))
            for start,end in zip(points,points[1:]):
                p.line(*start,*end,color,2.6,dash)
            for coord in points:
                p.marker(*coord,color,shape)
            key = x(1)-110+85*a
            p.line(key-17,350,key+17,350,color,2.6,dash)
            p.marker(key,350,color,shape)
            p.label(key+24,355,('Zero@C-Free' if j else 'Zero@C-Replay') if a else 'D1',16)
    return p


def models(data):
    p = Page(303,'Error and downstream contraction across earlier code experiments',
             'Paired local and stream-relative errors share a percentage axis. Tail ratios '
             'below one denote contraction. Drift grows on the 120B configuration only.')
    x = lambda v: 171+2.85*v
    z = lambda v: 506+(v-.5)*228
    p.label(6,22,'Model',17,bold=True)
    p.metric(x(50),22,'(a) Relative error (%)','left',stacked=True)
    p.label(z(.875),22,'(b) Tail ratio',17,bold=True,anchor='middle')
    p.label(z(.875),43,'Below 1 means contraction',15,SUB,anchor='middle')
    for t in (0,25,50,75,100):
        p.line(x(t),61,x(t),235,GRID if t else SUB)
        p.label(x(t),256,t,16,SUB,anchor='middle')
    p.line(x(0),235,x(100),235,SUB)
    for t in (.5,.75,1,1.25):
        p.line(z(t),61,z(t),235,INK if t==1 else GRID,1.6 if t==1 else 1,'2 4' if t==1 else '')
        p.label(z(t),256,f'{t:.2f}',16,SUB,anchor='middle')
    p.line(z(.5),235,z(1.25),235,SUB)
    for i,(k,name,detail) in enumerate([('30','Qwen3-Coder','30B, 16/48 layers'),
                                         ('120','gpt-oss','120B, 6/36 layers'),
                                         ('235','Qwen3','235B, 32/94 layers')]):
        y = 86+i*60
        d = data['context'][k]
        p.label(6,y-1,name,17,bold=True)
        p.label(6,y+18,detail,15,SUB)
        p.line(x(d['E']),y,x(d['rel']),y,'#93999D',1.7)
        p.marker(x(d['E']),y,BLUE)
        p.marker(x(d['rel']),y,SUB,'diamond')
        p.label(x(d['E'])+10,y-7,f"{d['E']:.2f}",15,BLUE,True,clear=True)
        p.label(x(d['rel'])-10,y-7,f"{d['rel']:.2f}",15,INK,anchor='end',clear=True)
        ratio = d['tail']
        style = (BLUE,'square') if ratio<1 else (RED,'diamond')
        p.line(z(ratio),y,z(1),y,style[0],2.4)
        p.marker(z(ratio),y,*style)
        p.label(z(ratio),y-12,f'{ratio:.3f}',15,INK,anchor='middle',clear=True)
    p.marker(184,286,BLUE)
    p.label(197,291,'Stream',16)
    p.marker(349,286,SUB,'diamond')
    p.label(363,291,'Local',16)
    return p


PHASE_FIGURES = (('controls',intervals), ('sessions',public), ('decay',decay),
           ('depth',depth), ('geometry',models))

FIGURES = (('mechanism',mechanism),) + PHASE_FIGURES


def render(results, check=True):
    folder = BASE.parent/'paper'/'figures'
    files = 0
    for name, build in FIGURES:
        for suffix, data in build(results).files().items():
            path = folder / (name+'.'+suffix)
            if check:
                require(path.read_bytes() == data, 'figure differs: '+path.name)
            else:
                path.write_bytes(data)
            files += 1
    return files


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('release', type=Path)
    parser.add_argument('--write', action='store_true', help='regenerate all SVG and PDF pairs')
    args = parser.parse_args()
    render(recount(args.release), not args.write)
