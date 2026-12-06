"""Genera el icono amigable del Cambiador de estilo en formato .ico."""
from math import sin, cos, pi
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

def crear_icono(destino="icono.ico"):
    s, n = 4, 256
    im = Image.new("RGB", (n*s, n*s))
    px = im.load()
    for y in range(n*s):
        t = y/(n*s-1)
        for x in range(n*s):
            u=x/(n*s-1)
            glow=max(0.0,1-(((u-.78)**2+(t-.2)**2)**.5)*1.4)
            px[x,y]=(int(7+10*t+12*glow),int(15+13*t+18*glow),int(48+28*t+38*glow))
    d=ImageDraw.Draw(im,"RGBA")
    p=lambda pts:[(int(x*s),int(y*s)) for x,y in pts]
    d.rounded_rectangle((7*s,7*s,249*s,249*s),radius=48*s,outline=(42,215,255,190),width=3*s)
    d.arc((99*s,32*s,157*s,93*s),180,510,fill=(210,249,255,255),width=10*s)
    d.line(p([(128,83),(42,126),(214,126)]),fill=(201,247,255,255),width=9*s,joint="curve")
    d.line(p([(42,126),(32,147),(224,147),(214,126)]),fill=(43,211,255,255),width=7*s,joint="curve")
    mask=Image.new("L",im.size,0)
    ImageDraw.Draw(mask).polygon(p([(75,127),(103,116),(118,138),(139,138),(155,116),(181,128),(201,211),(179,225),(128,232),(77,225),(55,211)]),fill=255)
    mask=mask.filter(ImageFilter.GaussianBlur(1.1*s))
    garment=Image.new("RGBA",im.size)
    gp=garment.load()
    for y in range(im.height):
        t=y/(im.height-1)
        for x in range(im.width):
            u=x/(im.width-1)
            gp[x,y]=(int(0+250*u),int(205-65*u+20*sin(t*pi)),int(240-15*u),255)
    im=Image.composite(garment.convert("RGB"),im,mask)
    d=ImageDraw.Draw(im,"RGBA")
    d.arc((47*s,128*s,207*s,239*s),195,345,fill=(255,190,205,190),width=3*s)
    d.line(p([(102,133),(91,180),(66,210)]),fill=(155,255,255,170),width=3*s)
    d.line(p([(155,133),(171,178),(190,210)]),fill=(255,194,215,150),width=3*s)
    cx,cy=198*s,70*s
    star=[]
    for i in range(8):
        a=-pi/2+i*pi/4
        r=(25 if i%2==0 else 6)*s
        star.append((cx+cos(a)*r,cy+sin(a)*r))
    d.polygon(star,fill=(255,177,150,255))
    im=im.resize((256,256),Image.Resampling.LANCZOS)
    Path(destino).parent.mkdir(parents=True,exist_ok=True)
    im.save(destino,format="ICO",sizes=[(256,256),(128,128),(64,64),(48,48),(32,32),(16,16)])

if __name__ == "__main__":
    crear_icono()
