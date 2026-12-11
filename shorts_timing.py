"""Bounded timing adjustment for Shorts; never replace generated motion with stills."""
import math

FPS=24

def plan(seconds, *, max_clip_seconds=5):
    if max_clip_seconds not in (5, 6):
        raise ValueError("Invalid narration clip limit")
    if not 6<=len(seconds)<=12 or any(not math.isfinite(s) or s<=0 for s in seconds):
        raise ValueError("Invalid raw narration durations")
    # Allow speech tempo 0.80x–1.25x and at most 0.65s pause per beat.
    lower=[max(12,math.ceil(s/1.25*FPS)) for s in seconds]
    upper=[min(max_clip_seconds*FPS,math.floor((s/.80+.65)*FPS)) for s in seconds]
    if any(a>b for a,b in zip(lower,upper)):
        limit_label = "five-second" if max_clip_seconds == 5 else "six-second"
        raise ValueError(f"A narration beat cannot fit within a {limit_label} motion clip")
    frames=[min(b,max(a,math.ceil(s*FPS))) for s,a,b in zip(seconds,lower,upper)]
    if sum(lower)>59*FPS or sum(upper)<24*FPS:
        raise ValueError("Narration cannot reach Shorts duration within natural pacing bounds")
    # Choose a comfortable 24.25s floor when feasible, with room for mux rounding.
    floor=min(sum(upper),math.ceil(24.25*FPS))
    while sum(frames)<floor:
        for i in range(len(frames)):
            if frames[i]<upper[i] and sum(frames)<floor:frames[i]+=1
    while sum(frames)>59*FPS:
        for i in range(len(frames)):
            if frames[i]>lower[i] and sum(frames)>59*FPS:frames[i]-=1
    result=[]
    for s,f in zip(seconds,frames):
        target=f/FPS
        # Preserve the original speed where feasible; distribute short pauses.
        spoken=min(target,max(s,min(target-.20,s/.8)))
        tempo=max(.8,min(1.25,s/spoken))
        result.append((f,tempo))
    return result
