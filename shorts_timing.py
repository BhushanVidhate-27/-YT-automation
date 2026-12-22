"""Bounded timing adjustment for Shorts; never replace generated motion with stills."""
import math

FPS=24

class NarrationTimingError(ValueError):
    """Speech exceeded the approved timing budget."""


def plan(seconds):
    if not 6<=len(seconds)<=12 or any(not math.isfinite(s) or s<=0 for s in seconds):
        raise ValueError("Invalid raw narration durations")
    # Allow speech tempo 0.80x–1.25x and at most 0.65s pause per beat.
    lower=[max(12,math.ceil(s/1.25*FPS)) for s in seconds]
    upper=[min(120,math.floor((s/.80+.65)*FPS)) for s in seconds]
    for i,(a,b) in enumerate(zip(lower,upper),1):
        if a>b:
            raise NarrationTimingError(f"Beat {i}: {seconds[i-1]:.2f}s speech cannot fit a five-second clip")
    frames=[min(b,max(a,math.ceil(s*FPS))) for s,a,b in zip(seconds,lower,upper)]
    if sum(lower)>59*FPS or sum(upper)<24*FPS:
        raise NarrationTimingError("Narration cannot reach Shorts duration within natural pacing bounds")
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
