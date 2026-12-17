"""Reproducible original SIGNAL / BLACK wallpaper; Pillow needed only to redraw."""
from pathlib import Path
import math, random
from PIL import Image, ImageDraw, ImageFont
W,H=1920,1280
image=Image.new("RGB",(W,H)); px=image.load()
for y in range(H):
    for x in range(W):
        g=math.exp(-(((x-1320)/610)**2+((y-594)/440)**2))*16
        n=((x*313+y*547+x*y%19)%14)/5+(1 if y%4==0 else 0)
        px[x,y]=(int(6+n+g*.43),int(9+n+g),int(8+n+g*.65))
d=ImageDraw.Draw(image)
def label(x,y,text,size,color="#799d7a",bold=False):
    name="DejaVuSansMono-Bold.ttf" if bold else "DejaVuSansMono.ttf"
    try: font=ImageFont.truetype(name,size)
    except OSError: font=ImageFont.load_default()
    d.text((x,y),text,font=font,fill=color)
for x in range(760,1770,33): d.line((x,306,x,962),fill="#182b1d")
for y in range(307,963,33): d.line((760,y,1770,y),fill="#182b1d")
d.rectangle((760,306,1770,962),outline="#364d34")
for x,y in ((760,306),(1770,306),(760,962),(1770,962)):
    d.line((x-8,y,x+8,y),fill="#b0f670",width=2)
    d.line((x,y-8,x,y+8),fill="#b0f670",width=2)
r=random.Random(7205)
for _ in range(140):
    x=r.randrange(780,1750);y=r.randrange(330,940)
    d.line((x,y,x+r.choice((2,4,8,16)),y),fill=r.choice(("#2b5c38","#234329","#3b7144")))
for k,y in enumerate((485,640,795)):
    p=[]
    for x in range(775,1755,3):
        f=(x-775)/980
        envelope=.25+math.exp(-((x-(1160+k*110))/175)**2)*1.1
        wave=(math.sin(f*(58-k*6)+k)+.32*math.sin(f*(270+k*21))+.15*math.sin(f*695))*(28-k*4)*envelope
        p.append((x,y+wave))
    d.line(p,fill="#284e30",width=9);d.line(p,fill=("#b8ff67","#80c654","#639743")[k],width=2)
    label(795,y-46,f"0{k+1}  //  LOCAL CHANNEL",11)
d.rectangle((1505,362,1734,388),fill="#b4f272")
label(1516,366,"LOCAL SIGNAL / RX",14,"#132216",True)
label(753,188,"SIGNAL / BLACK",69,"#d8f7b7",True)
label(760,268,"PROXIMITY STUDIES    /    001",15)
label(762,988,"//   NO NETWORK REQUIRED",14)
label(1418,988,"SURFACE  >  LOCAL CONSOLE",14)
d.line((112,110,1807,110),fill="#283b2b")
label(118,82,"RING LAB   /   FIELD SYSTEM",12)
label(1674,82,"SEATED MODE",12)
d.rectangle((119,1143,207,1147),fill="#80b549")
label(119,1160,"SIGNAL STUDY",11)
image.save(Path(__file__).with_name("signal-black.png"),optimize=True)
