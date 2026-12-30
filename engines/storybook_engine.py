"""Original, procedural 2D illustrated motion comics. No model weights or network.

The engine uses a small cast and keyword-selected scene templates, not semantic
image synthesis. Character art, backgrounds, props and motion are drawn locally.
"""
from __future__ import annotations

import math
from functools import lru_cache
import os
import random
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from modules.media import emit, executable, encode_options
from modules.validators import Storyboard, Scene

INK = "#302d45"
SKIN = "#f3cfb2"
SHADE = "#dba58f"
PALE = "#fff0d8"
NATIVE = {"16:9": (960,540), "9:16": (540,960)}
EXPORT = {"16:9": (1280,720), "9:16": (1080,1920)}

def scene_template(text: str) -> str:
    t = text.casefold()
    if any(x in t for x in ("umbrella","rain","drizzle","downpour")):
        return "rain"
    if any(x in t for x in ("crane","paper bird","origami")):
        if any(x in t for x in ("fall","reveals","revealing","drops","notebook")):
            return "reveal"
        return "note"
    if any(x in t for x in ("anonymous","love note","letter","reads","reading")):
        return "reading"
    if any(x in t for x in ("library","bookshelf","desk","classroom","book","college")):
        return "library"
    if any(x in t for x in ("night","moon","stars","midnight")):
        return "night"
    if any(x in t for x in ("forest","garden","park","tree","flower","mountain")):
        return "garden"
    return "street"

def gradient(size, top, bottom):
    im = Image.new("RGB", (1,size[1]))
    im.putdata([tuple(round(a+(b-a)*y/max(1,size[1]-1)) for a,b in zip(top,bottom)) for y in range(size[1])])
    return im.resize(size)

def poly(d, pts, fill, outline=INK, width=3):
    d.polygon(pts, fill=fill)
    if outline:
        d.line([*pts,pts[0]],fill=outline,width=width,joint="curve")

def background(template, size, seed):
    w,h=size
    indoor=template in {"note","reading","reveal","library"}
    night=template in {"night","rain"}
    top,bottom=((83,102,137),(179,183,190)) if template=="rain" else ((34,40,79),(119,115,159)) if night else ((242,207,168),(255,238,204)) if indoor else ((103,176,208),(255,221,176))
    im=gradient(size,top,bottom)
    d=ImageDraw.Draw(im)
    rng=random.Random(seed)
    if indoor:
        # Perspective shelves, a window, warm floor and detailed book spines.
        floor=int(h*.76); d.rectangle((0,floor,w,h),fill="#ae7968")
        for y in range(floor,h, max(10,h//22)):
            d.line((0,y,w,y),fill="#936658",width=2)
        for x in range(-w,w*2,max(30,w//8)):
            d.line((w*.5,floor,x,h),fill="#99695d",width=2)
        for left in (0,int(w*.73)):
            right=min(w,left+int(w*.27))
            d.rectangle((left,h*.08,right,h*.74),fill="#875e53",outline="#5f4546",width=4)
            for row in range(4):
                y0=int(h*(.10+.158*row)); y1=int(h*(.25+.158*row))
                d.rectangle((left+5,y0,right-5,y1),fill="#644c49")
                x=left+8
                while x<right-12:
                    bw=rng.randrange(max(5,w//100),max(8,w//42))
                    bh=rng.randrange(max(12,int((y1-y0)*.58)),max(14,y1-y0-3))
                    color=rng.choice(["#c68174","#e4c18a","#7c9691","#8d85a6","#d6a27c","#b5c9bd"])
                    d.rounded_rectangle((x,y1-bh,min(x+bw,right-5),y1-2),radius=2,fill=color)
                    d.line((x+2,y1-bh+5,min(x+bw-1,right-5),y1-bh+5),fill=PALE,width=1)
                    x+=bw+3
                d.rectangle((left,y1,right,y1+4),fill="#b98265")
        x0,x1=int(w*.31),int(w*.69); y0,y1=int(h*.08),int(h*.57)
        d.rectangle((x0-7,y0-7,x1+7,y1+7),fill="#a87562",outline="#654f51",width=3)
        d.rectangle((x0,y0,x1,y1),fill="#bfdce2")
        d.ellipse((x0+w*.04,y0+h*.07,x0+w*.17,y0+h*.20),fill="#fff2c4")
        for k in range(6):
            px=x0+(x1-x0)*k/5; py=y1-rng.randint(15,max(16,int(h*.075)))
            d.ellipse((px-w*.08,py,px+w*.08,y1+8),fill=rng.choice(["#9ab29b","#b1c2a1","#a2baa8"]))
        d.line(((x0+x1)//2,y0,(x0+x1)//2,y1),fill="#bb8d72",width=6)
        d.line((x0,(y0+y1)//2,x1,(y0+y1)//2),fill="#bb8d72",width=6)
        light=Image.new("RGBA",size); ld=ImageDraw.Draw(light)
        ld.polygon([(x0,y1),(x1,y1),(w,h),(w*.12,h)],fill=(255,228,160,40))
        im=Image.alpha_composite(im.convert("RGBA"),light).convert("RGB")
    else:
        ground=int(h*.73)
        if template=="night":
            d.ellipse((w*.65,h*.10,w*.74,h*.10+w*.09),fill="#f8e7b4")
            for _ in range(50):
                x,y=rng.randrange(w),rng.randrange(max(1,ground//2))
                d.ellipse((x,y,x+2,y+2),fill="#eee3d0")
        elif template!="rain":
            d.ellipse((w*.63,h*.08,w*.81,h*.08+w*.18),fill="#fff0bd")
        for i in range(12):
            x=int(i*w/12); bh=rng.randint(int(h*.08),int(h*.26)); bw=w//11
            color=rng.choice(["#8c9aaf","#98a4b3","#a5a5bd"]) if night else rng.choice(["#a7bbc0","#b7b9ba","#c9c5bd"])
            d.rectangle((x,ground-bh,x+bw,ground),fill=color)
            for yy in range(ground-bh+9,ground-7,15):
                for xx in range(x+5,x+bw-5,13):
                    d.rectangle((xx,yy,xx+4,yy+6),fill="#d5c8a1" if night else "#e6dcca")
        d.rectangle((0,ground,w,h),fill="#6f7e89" if night else "#bfaaa0")
        for idx in range(4):
            y=ground+(h-ground)*idx/4
            d.line((0,y,w,y),fill="#88939a" if night else "#aa958e",width=2)
        if template in {"street","garden"}:
            for x in (w*.07,w*.94):
                d.line((x,h*.22,x,h*.79),fill="#786556",width=max(5,w//75))
                for dx,dy,rad in [(-.07,.13,.13),(.04,.10,.16),(.13,.21,.11),(-.09,.28,.11)]:
                    cx=x+w*dx; cy=h*dy;r=w*rad
                    d.ellipse((cx-r,cy-r,cx+r,cy+r),fill=rng.choice(["#708f80","#86a28b","#a1b498"]))
        if template=="rain":
            for _ in range(20):
                x=rng.randrange(w); y=rng.randrange(ground,h)
                d.ellipse((x,y,x+rng.randint(10,60),y+2),fill="#96aab9")
    return im

def actor(role, blink=False, blush=False, smile=False):
    """An original cel-shaded cast. Coordinates are local to a 240x340 sprite."""
    im=Image.new("RGBA",(240,340)); d=ImageDraw.Draw(im)
    girl=role=="meera"
    hair="#443344" if girl else "#23364b"; hairlight="#765265" if girl else "#476079"
    coat="#c77588" if girl else "#344f71"; dark="#a25771" if girl else "#253e5c"
    # Back hair / torso
    if girl:
        poly(d,[(63,69),(174,64),(192,151),(188,232),(139,248),(59,224),(45,142)],hair)
        poly(d,[(176,106),(187,168),(177,223),(160,237),(166,157)],hairlight,None)
    poly(d,[(101,180),(135,180),(143,207),(182,220),(209,280),(210,339),(30,339),(31,280),(55,220),(92,207)],coat)
    poly(d,[(154,211),(184,230),(202,286),(201,339),(161,339),(145,271)],dark,None)
    poly(d,[(88,198),(102,184),(136,184),(153,211),(120,244)],SKIN)
    poly(d,[(88,206),(120,244),(74,269),(57,229)],"#fff0dc")
    poly(d,[(151,206),(120,244),(164,267),(184,229)],"#fff0dc")
    if girl:
        poly(d,[(112,245),(85,230),(83,256),(111,258),(118,271),(127,256),(154,256),(155,229),(128,244)],"#913e60")
        d.ellipse((111,239,128,255),fill="#d08892",outline=INK,width=2)
    else:
        poly(d,[(115,242),(126,242),(133,290),(120,305),(107,290)],"#c2986c")
    # Neck shadow, ears, face
    d.rounded_rectangle((101,167,138,207),radius=10,fill=SHADE,outline=INK,width=2)
    d.ellipse((62,115,83,149),fill=SKIN,outline=INK,width=2)
    d.ellipse((157,115,177,149),fill=SKIN,outline=INK,width=2)
    poly(d,[(77,82),(92,62),(147,62),(163,81),(167,136),(156,166),(138,185),(119,190),(99,182),(81,161),(72,137)],SKIN)
    poly(d,[(155,91),(165,113),(160,148),(148,171),(119,190),(135,170),(150,136)],SHADE,None)
    # Bangs and silhouette
    if girl:
        poly(d,[(63,133),(57,96),(60,60),(78,37),(109,26),(152,31),(178,53),(186,90),(178,135),(164,115),(156,79),(142,108),(136,74),(113,107),(104,75),(87,112),(78,144)],hair)
        poly(d,[(67,66),(85,44),(111,36),(146,41),(164,55),(139,47),(104,50),(79,70)],hairlight,None)
        d.ellipse((160,84,174,98),fill="#f3c687",outline=INK,width=2)
    else:
        poly(d,[(63,131),(53,97),(60,69),(52,48),(82,50),(86,26),(112,39),(133,22),(147,40),(178,36),(174,57),(190,71),(178,91),(173,130),(160,111),(152,83),(131,105),(124,79),(99,103),(100,75),(81,113),(77,140)],hair)
        poly(d,[(67,72),(95,49),(119,47),(143,42),(165,51),(144,58),(122,60),(93,69)],hairlight,None)
    # Brows, anime eyes, iris highlights.
    for ex in (99,144):
        d.line((ex-13,116,ex+10,113),fill=hair,width=3)
        if blink:
            d.arc((ex-13,124,ex+13,138),0,180,fill=INK,width=3)
        else:
            d.ellipse((ex-13,121,ex+13,140),fill="#fff7eb",outline=INK,width=2)
            d.ellipse((ex-6,121,ex+7,140),fill="#886172" if girl else "#718e9c",outline=INK,width=1)
            d.ellipse((ex-2,125,ex+4,136),fill=INK)
            d.ellipse((ex-5,123,ex-1,128),fill="white")
            d.line((ex-13,124,ex-8,121,ex+10,121),fill=INK,width=3)
    d.line((120,138,117,149,121,150),fill="#ac786b",width=2)
    if smile: d.arc((109,151,132,166),0,180,fill="#8e4b61",width=3)
    else: d.line((114,160,126,161),fill="#a65e67",width=2)
    if blush:
        for ex in (90,149):
            for k in range(3): d.line((ex-5+k*5,146,ex-2+k*5,151),fill="#d78b90",width=2)
    return im

def crane(d, x, y, scale=1.0, angle=0):
    def pt(px,py):
        c,s=math.cos(angle),math.sin(angle)
        return (x+scale*(px*c-py*s),y+scale*(px*s+py*c))
    for coords,color in [([(-42,4),(-17,-15),(5,1),(0,20)],"#fff2db"),
                         ([(0,20),(5,1),(35,-24),(25,4)],"#f5cfb6"),
                         ([(0,20),(-10,-2),(-27,-34),(-14,-27),(5,1)],"#fffae9"),
                         ([(5,1),(28,7),(44,-3),(34,12),(0,20)],"#d2a4a6")]:
        poly(d,[pt(*p) for p in coords],color,INK,2)

@lru_cache(maxsize=8)
def font_at(size):
    for name in (str(Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"/"arial.ttf"),"DejaVuSans.ttf","Arial.ttf"):
        try: return ImageFont.truetype(name,size)
        except OSError: pass
    return ImageFont.load_default(size=size)

def captions(im, text):
    if not text.strip(): return
    w,h=im.size; font=font_at(max(16,round(w*.031)))
    words=text.split(); lines=[]; line=""
    for word in words:
        trial=(line+" "+word).strip()
        if font.getlength(trial)>w*.82 and line:
            lines.append(line); line=word
        else: line=trial
    if line: lines.append(line)
    # Keep the mobile-safe overlay legible. Full dialogue is always in the SRT.
    if len(lines)>3: lines=lines[:3]; lines[-1]=lines[-1].rstrip(" .…")+"…"
    overlay=Image.new("RGBA",im.size); d=ImageDraw.Draw(overlay)
    row=max(20,round(w*.041)); height=row*len(lines)+16
    y=int(h*(.85 if h>w else .88))-height//2
    d.rounded_rectangle((w*.06,y-8,w*.94,y+height),radius=10,fill=(27,25,44,210))
    for i,line in enumerate(lines):
        d.text((w/2,y+row*i),line,font=font,fill="#fff4e3",anchor="mt",stroke_width=1,stroke_fill="#282239")
    return Image.alpha_composite(im.convert("RGBA"),overlay).convert("RGB")

class Shot:
    def __init__(self, scene: Scene, aspect: str):
        self.scene=scene; self.w,self.h=NATIVE[aspect]
        self.kind=scene_template(scene.description)
        self.bg=background(self.kind,(self.w,self.h),scene.seed)
        self.sprites={(role,bl,sm):actor(role,bl,sm or role=="meera",sm) for role in ("arjun","meera") for bl in (False,True) for sm in (False,True)}
        self.scaled={}
        rng=random.Random(scene.seed+31)
        self.particles=[(rng.random(),rng.random(),rng.uniform(.08,.22)) for _ in range(35)]

    def frame(self, t, caption=""):
        w,h=self.w,self.h; s=self.scene
        p=min(1,max(0,t/max(s.duration,.1))); m=s.motion_intensity
        indoor=self.kind in {"note","reading","reveal","library"}
        im=self.bg.convert("RGBA"); d=ImageDraw.Draw(im)
        # Desk stands behind the characters. Actor bob, blink and prop movement
        # are independent of the optional camera movement.
        if indoor:
            d.rounded_rectangle((w*.09,h*.665,w*.91,h*.91),radius=10,fill="#76594f",outline=INK,width=3)
        height=round(min(h*.70,w*.79)); width=round(height*240/340)
        if self.kind=="reading": centers=(.22,.64); vis=(.76,1.12)
        else: centers=(.31,.69); vis=(1,1)
        for i,role in enumerate(("arjun","meera")):
            bob=math.sin(t*2.0+i*1.3)*h*.006*m
            dx=math.sin(t*1.3+i)*w*.009*m
            if self.kind=="rain": dx+=(1 if i==0 else -1)*w*.075*p
            blinking=(t+i*.7)%3.8<.11 and t>.2 and m>0
            smiling=self.kind in {"reading","rain"} or (self.kind=="reveal" and p>.55)
            sh=round(height*vis[i]); sw=round(width*vis[i])
            key=(role,blinking,smiling,sw,sh)
            if key not in self.scaled:
                self.scaled[key]=self.sprites[(role,blinking,smiling)].resize((sw,sh),Image.Resampling.LANCZOS)
            sprite=self.scaled[key]
            x=round(w*centers[i]-sw/2+dx); y=round(h*(.84 if indoor else 1.025)-sh+bob)
            im.alpha_composite(sprite,(x,y))
        d=ImageDraw.Draw(im)
        if indoor:
            # Foreground table and hands/book, with moving paper crane.
            poly(d,[(w*.10,h*.79),(w*.90,h*.79),(w*.98,h*.94),(w*.02,h*.94)],"#c99b7a","#79544c",3)
            d.line((w*.02,h*.94,w*.98,h*.94),fill="#704c48",width=4)
            cx=w*.55; cy=h*.855
            poly(d,[(cx-w*.10,cy-h*.035),(cx,cy-h*.02),(cx+w*.10,cy-h*.035),(cx+w*.10,cy+h*.045),(cx,cy+h*.055),(cx-w*.10,cy+h*.045)],"#fff0d5",INK,2)
            d.line((cx,cy-h*.02,cx,cy+h*.055),fill="#ba9277",width=2)
            if self.kind in {"note","reading","reveal"}:
                if self.kind=="note":
                    x=w*(.30+.28*p*m); y=h*.77
                elif self.kind=="reveal":
                    x=w*(.36+.12*p*m); y=h*(.53+.25*p*m)
                else: x=w*.66; y=h*.77
                crane(d,x,y,max(.67,w/960),math.sin(t*2)*.12*m if self.kind!="reading" else 0)
        if self.kind=="rain":
            # Wide two-person umbrella and falling rain.
            cx=w*.50; cy=h*.27; r=min(w*.40,h*.36)
            d.pieslice((cx-r,cy-r*.48,cx+r,cy+r*.48),180,360,fill="#b85170",outline=INK,width=3)
            d.line((cx,cy,cx,cy+h*.40),fill="#3a3a55",width=4)
            for k in (-.66,0,.66):
                d.line((cx,cy-r*.48,cx+k*r,cy),fill="#e090a0",width=2)
        # Atmospheric particles: small rain strokes or soft dust.
        for px,py,v in self.particles:
            x=(px*w+t*w*.018*m)%w; y=(py*h+t*v*h*m)%h
            if self.kind=="rain":
                d.line((x,y,x-w*.012,y+h*.027),fill=(215,233,250,160),width=2)
            elif indoor or self.kind=="garden":
                d.ellipse((x,y,x+2,y+2),fill=(255,245,207,180))
        im=im.convert("RGB")
        if s.camera in {"zoom","dolly","pan"} and m>0:
            z=1+.06*m*(p if s.camera!="pan" else 1)
            cw,ch=round(w/z),round(h/z)
            left=round((w-cw)*(p if s.camera=="pan" else .5)); top=(h-ch)//2
            im=im.crop((left,top,left+cw,top+ch)).resize((w,h),Image.Resampling.BICUBIC)
        return captions(im,caption) if caption else im

def keyframe(prompt, aspect, seed, output):
    scene=Scene(id="preview",description=prompt or "An original illustrated scene",seed=int(seed))
    Shot(scene,aspect).frame(1).save(output)
    return str(output)

def scene_caption(scene: Scene, describe: bool):
    return scene.dialogue.strip() or (scene.description.strip() if describe else "")

def _write_video(board, output, describe=True, burn=True, progress=None):
    """Stream a bounded number of frames to FFmpeg; never retain full clips in RAM."""
    native=NATIVE[board.aspect_ratio]; target=EXPORT[board.aspect_ratio]
    fps=min(board.fps,30)
    counts=[max(1,round(scene.duration*fps)) for scene in board.scenes]
    total=sum(counts); done=0
    cmd=[executable("ffmpeg"),"-hide_banner","-loglevel","error","-y",
         "-f","rawvideo","-pix_fmt","rgb24","-s",f"{native[0]}x{native[1]}","-r",str(fps),"-i","pipe:0",
         "-an","-vf",f"scale={target[0]}:{target[1]}:flags=lanczos,fps={board.fps},setsar=1",
         "-filter_threads","1",*encode_options(),str(output)]
    with tempfile.TemporaryFile() as errors:
        proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=errors)
        try:
            for scene,count in zip(board.scenes,counts):
                shot=Shot(scene,board.aspect_ratio); caption=scene_caption(scene,describe) if burn else ""
                for index in range(count):
                    proc.stdin.write(shot.frame(index/fps,caption).tobytes())
                    done+=1
                    if done%max(1,fps//3)==0:
                        emit(progress,done/total*.98,f"Illustrating {scene.id}: {done}/{total} frames")
            proc.stdin.close()
            if proc.wait()!=0:
                errors.seek(0)
                raise RuntimeError("Storybook encoder failed: "+errors.read().decode(errors="replace")[-1200:])
        except (Exception, KeyboardInterrupt):
            if proc.poll() is None:
                proc.kill(); proc.wait()
            Path(output).unlink(missing_ok=True)
            raise
        finally:
            if proc.stdin and not proc.stdin.closed: proc.stdin.close()
    emit(progress,1,"Illustrated motion comic exported")
    return str(output),[n/fps for n in counts]

def render_board(board: Storyboard, output, describe=True, burn=True, progress=None):
    if len(board.scenes)>12 or sum(s.duration for s in board.scenes)>120:
        raise ValueError("CPU Storybook is limited to 12 scenes and 120 seconds per export.")
    return _write_video(board,output,describe,burn,progress)

def animate(prompt,output,aspect,seconds,fps,seed,camera,motion,progress=None):
    scene=Scene(id="shot",description=prompt or "An original illustrated scene",duration=seconds,seed=int(seed),
                camera=camera,motion_intensity=motion)
    # The shared animation interface also permits 16 fps. Generate at 24 then normalize
    # only here, preserving the normal Storyboard fps constraints.
    board=Storyboard(title="Storybook shot",aspect_ratio=aspect,fps=fps if fps!=16 else 24,scenes=[scene])
    video,_=render_board(board,output,False,False,progress)
    if fps==16:
        from modules.media import ffmpeg
        temp=Path(output).with_suffix(".16.mp4")
        ffmpeg(["-i",video,"-vf","fps=16",*encode_options(),temp],seconds)
        temp.replace(output)
    return video
