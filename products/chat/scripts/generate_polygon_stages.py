#!/usr/bin/env python3
"""Generate polygon draw base symptom stage images (SVG kind polygon) for all crops — illustrative, not field photo."""
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
BASE = Path(__file__).resolve().parents[1] / "web" / "public" / "assets" / "crops_stagewise-disease"
BASE.mkdir(parents=True, exist_ok=True)
CROPS = [
    ("cotton","bollworm"),("soybean","mosaic"),("tomato","blight"),("chilli","curl"),("onion","purple"),
    ("sugarcane","borer"),("rice","blast"),("wheat","rust"),("maize","faw"),("brinjal","borer"),
    ("pomegranate","blight"),("grape","mildew"),("banana","sigatoka"),("gram","borer"),("tur","wilt"),
    ("groundnut","tikka"),("ginger","rot"),("turmeric","spot"),("garlic","blotch"),("mango","anthracnose"),
    ("custard_apple","mealybug"),("citrus","canker"),("pulses","borer"),("vegetable","general")
]
STAGES = [("initial","Initial 5-10%",0.07),("moderate","Moderate 20-40%",0.28),("severe","Severe >60%",0.62)]
def font(s=16):
    for p in ["C:/Windows/Fonts/Nirmala.ttf","C:/Windows/Fonts/segoeui.ttf"]:
        if os.path.exists(p):
            try: return ImageFont.truetype(p,s)
            except: pass
    return ImageFont.load_default()
W,H=800,600
def draw_one(crop,slug,stage,label,density):
    img=Image.new("RGB",(W,H),(15,30,15))
    d=ImageDraw.Draw(img,"RGBA")
    # gradient
    for y in range(H):
        t=y/H
        r=int(40*(1-t)+15); g=int(100*(1-t)+30); b=int(40*(1-t)+20)
        d.line([(0,y),(W,y)], fill=(r,g,b))
    # polygon leaves (SVG kind polygon)
    import random
    random.seed(hash((crop,slug,stage)) % 2**32)
    base=(40,120,40)
    for i in range(7):
        x=80+(i%4)*180+random.randint(-15,15)
        y=120+(i//4)*220+random.randint(-10,10)
        # polygon leaf shape (hexagon-like)
        pts=[(x+80,y+10),(x+140,y+20),(x+160,y+45),(x+140,y+70),(x+80,y+80),(x+20,y+45)]
        col=(base[0]+random.randint(-10,10), base[1]+random.randint(-10,10), base[2]+random.randint(-10,10))
        d.polygon(pts, fill=col, outline=(30,60,30), width=2)
        # lesions as polygons
        n=int(density*12)
        for _ in range(n):
            lx=x+random.randint(30,130); ly=y+random.randint(15,60); r=random.randint(6,12)+int(density*8)
            # brown polygon lesion
            lesion=[(lx-r,ly),(lx,ly-r),(lx+r,ly),(lx,ly+r)]
            d.polygon(lesion, fill=(120,60,20), outline=(80,40,10))
    # title bar
    d.rectangle([0,0,W,52], fill=(0,0,0,160))
    d.text((14,10), f"{crop} {slug} - {stage} (Polygon Illustrative)", font=font(16), fill=(255,255,255))
    d.text((14,30), "Polygon Draw Base - Illustrative, Not Field Photo", font=font(11), fill=(200,200,200))
    # bottom bar
    d.rectangle([0,H-40,W,H], fill=(0,0,0,170))
    d.text((14,H-28), f"Stage: {stage} | Polygon Base Illustrative | Density {int(density*100)}% | Not ICAR", font=font(11), fill=(180,180,180))
    return img

for crop,slug in CROPS:
    for stage,label,density in STAGES:
        img=draw_one(crop,slug,stage,label,density)
        # keep original base name for backward compat, plus stage-specific
        # stage-specific
        fpath=BASE / f"{crop}_{slug}_{stage}.webp"
        img.save(fpath,"WEBP",quality=70,method=4)
        print(f"polygon {fpath.name} {fpath.stat().st_size//1024}KB")
print("done polygon stages")
