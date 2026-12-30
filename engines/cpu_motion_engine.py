from modules.media import ffmpeg, emit, encode_options, frame_filter

def animate(start, output, width, height, seconds, fps, camera, strength, end=None, progress=None):
    if not start:
        raise ValueError("CPU camera-motion mode requires a reference image.")
    frames = max(1, round(seconds * fps))
    strength = max(0, min(1, float(strength)))
    zoom = f"1+{.18*strength:.4f}*on/{frames}" if camera in {"zoom", "dolly"} else f"{1+.12*strength:.4f}" if camera == "pan" else "1"
    x = f"(iw-iw/zoom)*on/{frames}" if camera == "pan" else "(iw-iw/zoom)/2"
    base = frame_filter(width*2,height*2)
    z = f"{base},zoompan=z='{zoom}':x='{x}':y='(ih-ih/zoom)/2':d={frames}:s={width}x{height}:fps={fps},format=yuv420p"
    emit(progress, 0, "Animating reference still (camera motion only)")
    if end:
        # Blend the final part toward the user's chosen end image.
        offset = max(.01, seconds*.75)
        filt = f"[0:v]{z},settb=AVTB[v0];[1:v]{frame_filter(width,height)},fps={fps},format=yuv420p,settb=AVTB[v1];[v0][v1]xfade=transition=fade:duration={seconds-offset}:offset={offset}[v]"
        args = ["-i", start, "-loop", "1", "-i", end, "-filter_complex", filt, "-map", "[v]"]
    else:
        args = ["-i", start, "-vf", z]
    ffmpeg([*args,"-frames:v", frames,"-an",*encode_options(),output], seconds, progress)
    return str(output)
