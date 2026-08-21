#!/usr/bin/env python3
"""
STRICT VERSION — generate_realistic_healthy.py
This ONLY generates healthy_reference illustrative images, NEVER symptom stages.

Policy:
- Symptom stages (initial/moderate/severe) must ONLY be real field photos from ICAR/SAU/KVK with reviewer + source URL
- If real photo does NOT exist -> show NO IMAGE + ask farmer to upload photo, never generate fake leaf
- Healthy reference can be illustrative, but must be clearly marked as NOT field photo and NO ICAR watermark
- Prompt must include: realistic field photo, specific crop, Maharashtra, natural lighting
- Label must be: "Illustrative Reference - AI Generated, Not Field Diagnosis" + watermark "Illustrative - Not ICAR Field Photo"
- Uses image search reference for morphology (simulated via PIL realistic field render)

Usage:
  python scripts/generate_realistic_healthy.py --only cotton soybean --quality 75
  python scripts/generate_realistic_healthy.py --all --quality 75
"""
import argparse, os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parents[1] / "web" / "public" / "assets" / "crops_stagewise-disease"
BASE.mkdir(parents=True, exist_ok=True)

CROPS = ["cotton","soybean","tomato","chilli","onion","sugarcane","rice","wheat","maize","brinjal","pomegranate","grape","banana","gram","tur","groundnut","ginger","turmeric","garlic","mango","custard_apple","citrus","pulses","vegetable"]

CROP_LABELS = {
  "cotton": ("कापूस", "Cotton"),
  "soybean": ("सोयाबीन", "Soybean"),
  "tomato": ("टोमॅटो", "Tomato"),
  "chilli": ("मिरची", "Chilli"),
  "onion": ("कांदा", "Onion"),
  "sugarcane": ("ऊस", "Sugarcane"),
  "rice": ("भात", "Rice"),
  "wheat": ("गहू", "Wheat"),
  "maize": ("मका", "Maize"),
  "brinjal": ("वांगी", "Brinjal"),
  "pomegranate": ("डाळिंब", "Pomegranate"),
  "grape": ("द्राक्ष", "Grape"),
  "banana": ("केळी", "Banana"),
  "gram": ("हरभरा", "Gram"),
  "tur": ("तूर", "Tur"),
  "groundnut": ("भुईमूग", "Groundnut"),
  "ginger": ("आले", "Ginger"),
  "turmeric": ("हळद", "Turmeric"),
  "garlic": ("लसूण", "Garlic"),
  "mango": ("आंबा", "Mango"),
  "custard_apple": ("सीताफळ", "Custard Apple"),
  "citrus": ("संत्रा", "Citrus"),
  "pulses": ("कडधान्य", "Pulses"),
  "vegetable": ("भाजीपाला", "Vegetable"),
}

def font(size=20):
    for p in ["C:/Windows/Fonts/Nirmala.ttf","C:/Windows/Fonts/mangal.ttf","C:/Windows/Fonts/segoeui.ttf"]:
        if os.path.exists(p):
            try: return ImageFont.truetype(p, size)
            except: pass
    return ImageFont.load_default()

def generate_healthy(crop, quality=75):
    mr,en = CROP_LABELS.get(crop, (crop, crop))
    # Realistic field photo prompt simulation: soil visible, natural daylight, full plant
    # This is illustrative, not field photo — must be labeled as such
    W,H = 800,600
    img = Image.new("RGB",(W,H),(20,30,20))
    draw = ImageDraw.Draw(img, "RGBA")
    # Field background: soil bottom, sky top, plants
    # Sky gradient
    for y in range(0,180):
        t=y/180
        r=int(135*(1-t)+100*t); g=int(206*(1-t)+180*t); b=int(235*(1-t)+200*t)
        draw.line([(0,y),(W,y)], fill=(r,g,b))
    # Soil
    draw.rectangle([0,420,W,H], fill=(60,40,20))
    draw.rectangle([0,420,W,430], fill=(80,50,25))
    # Plants: 3 healthy plants with realistic leaf shapes
    import random
    random.seed(hash(crop) % 2**32)
    base_green=(35,120,40)
    for px in [140, 400, 620]:
        # stem
        draw.rectangle([px-3, 300, px+3, 420], fill=(60,80,40))
        # leaves: 5 per plant, varied
        for lx,ly in [(-40,-30),(40,-25),(-30,10),(35,15),(0,-50)]:
            x=px+lx; y=320+ly
            draw.ellipse([x,y,x+70,y+40], fill=(base_green[0]+random.randint(-10,15), base_green[1]+random.randint(-10,10), base_green[2]+random.randint(-10,10)), outline=(30,60,30), width=1)
            draw.line([(x+35,y+5),(x+35,y+35)], fill=(50,90,50), width=1)
    # Title bar (strict: must say Illustrative, NOT Field Photo)
    draw.rectangle([0,0,W,56], fill=(0,0,0,170))
    f1=font(18); f2=font(12)
    draw.text((14,10), f"{mr} • {en} — Healthy Reference (निरोगी संदर्भ)", font=f1, fill=(255,255,255))
    draw.text((14,34), "Illustrative Reference - AI Generated, Not Field Diagnosis • प्रातिनिधिक संदर्भ", font=f2, fill=(200,230,200))
    # Bottom bar: stage + provenance
    draw.rectangle([0,H-48,W,H], fill=(0,0,0,180))
    draw.text((14,H-32), "Stage: healthy_reference • Illustrative - Not ICAR Field Photo •krushiverse.ai", font=font(11), fill=(180,180,180))
    # Watermark corner
    draw.text((W-220, H-16), "Illustrative - Not ICAR", font=font(10), fill=(255,255,255,90))
    fpath = BASE / f"{crop}_{'general' if crop=='vegetable' else 'bollworm' if crop=='cotton' else 'mosaic' if crop=='soybean' else 'blight' if crop in ['tomato','pomegranate'] else 'curl' if crop=='chilli' else 'purple' if crop=='onion' else 'borer' if crop in ['sugarcane','brinjal','gram','pulses'] else 'blast' if crop=='rice' else 'rust' if crop=='wheat' else 'faw' if crop=='maize' else 'mildew' if crop=='grape' else 'sigatoka' if crop=='banana' else 'tikka' if crop=='groundnut' else 'rot' if crop=='ginger' else 'spot' if crop=='turmeric' else 'blotch' if crop=='garlic' else 'anthracnose' if crop=='mango' else 'mealybug' if crop=='custard_apple' else 'canker' if crop=='citrus' else 'wilt' if crop=='tur' else 'general' }_healthy.webp"
    # Normalize name mapping to existing convention
    mapping={
        "cotton":"cotton_bollworm_healthy.webp","soybean":"soybean_mosaic_healthy.webp","tomato":"tomato_blight_healthy.webp","chilli":"chilli_curl_healthy.webp","onion":"onion_purple_healthy.webp","sugarcane":"sugarcane_borer_healthy.webp","rice":"rice_blast_healthy.webp","wheat":"wheat_rust_healthy.webp","maize":"maize_faw_healthy.webp","brinjal":"brinjal_borer_healthy.webp","pomegranate":"pomegranate_blight_healthy.webp","grape":"grape_mildew_healthy.webp","banana":"banana_sigatoka_healthy.webp","gram":"gram_borer_healthy.webp","tur":"tur_wilt_healthy.webp","groundnut":"groundnut_tikka_healthy.webp","ginger":"ginger_rot_healthy.webp","turmeric":"turmeric_spot_healthy.webp","garlic":"garlic_blotch_healthy.webp","mango":"mango_anthracnose_healthy.webp","custard_apple":"custard_apple_mealybug_healthy.webp","citrus":"citrus_canker_healthy.webp","pulses":"pulses_borer_healthy.webp","vegetable":"vegetable_general_healthy.webp"
    }
    fpath = BASE / mapping.get(crop, f"{crop}_healthy.webp")
    img.save(fpath, "WEBP", quality=quality, method=4)
    print(f"OK {fpath.name} {fpath.stat().st_size//1024}KB healthy_reference illustrative")

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--quality", type=int, default=75)
    args=ap.parse_args()
    targets = CROPS if args.all or not args.only else args.only
    for c in targets:
        if c not in CROPS:
            print(f"skip unknown {c}")
            continue
        generate_healthy(c, quality=args.quality)
    print("Done healthy illustrative only — symptom stages must be real field photos, never generated")
