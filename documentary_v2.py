"""Illustrated history documentary generator. Publishing is deliberately disabled."""
import os, json, re, time, math, base64, io, random, subprocess, hashlib
from pathlib import Path
import requests
from PIL import Image
import documentary_enhancements as enh
import video_editor_agent as editor
import shot_density
import kaggle_motion
import free_visual_providers as free_media
import production_standards as standards
import captioning
import script_narration as spoken_script
import audio_engine
import episode_checkpoint
import kaggle_image
import editorial_profiles as profiles
import youtube_packaging as youtube_package
import visual_prompting
import image_contracts as ic

OUT=Path("output"); OUT.mkdir(exist_ok=True)
WORK=OUT/"scenes"; WORK.mkdir(exist_ok=True)
TOPICS=["The engineering behind Roman aqueducts","How the Indus Valley cities managed water","The rise and decline of the Mali Empire","The history of the Silk Road trade networks"]
TRANSIENT={429,500,502,503,504,524}
STYLE="Cinematic hand-painted 2D history documentary illustration, storybook animation background, clear foreground and background, detailed period clothing and architecture, soft atmospheric lighting, muted rich colors, natural human figures, historically plausible scene, no writing, no logos, no watermark. "

def post(url,headers,payload,attempts=3):
    if os.getenv("MANUAL_FULL_PIPELINE") == "true":
        attempts=min(attempts,2)
    for i in range(attempts):
        try:
            r=requests.post(url,headers=headers,json=payload,timeout=110)
            if r.status_code not in TRANSIENT:
                r.raise_for_status()
                return r
            problem="HTTP "+str(r.status_code)
        except (requests.ConnectionError,requests.Timeout) as e:
            problem=type(e).__name__
        if i==attempts-1: raise RuntimeError("API failed after retries: "+problem)
        print(problem,"retrying",flush=True)
        time.sleep(3 if os.getenv('MANUAL_FULL_PIPELINE') == 'true' else 3*2**i)

def llm(prompt):
    try:
        return primary_llm(prompt)
    except (RuntimeError, requests.RequestException, ValueError, KeyError, IndexError) as exc:
        if os.getenv('MANUAL_FULL_PIPELINE') != 'true' or not os.getenv('GEMINI_API_KEY'):
            raise
        print('Primary text provider unavailable; using Gemini backup:', type(exc).__name__, flush=True)
        from gemini_fallback import generate_json
        return generate_json('Return a complete JSON object matching the requested schema.', prompt, max_output_tokens=16384)


def primary_llm(prompt):
    r=post(os.environ["MODEL_BASE_URL"].rstrip("/")+"/chat/completions",{"Authorization":"Bearer "+os.environ["MODEL_API_KEY"]},{"model":os.environ["MODEL_NAME"],"messages":[{"role":"user","content":prompt}],"response_format":{"type":"json_object"}})
    response=r.json()
    choice=response["choices"][0]
    usage=response.get("usage") or {}
    finish=choice.get("finish_reason")
    # Record only counters and a known finish reason; never raw model output or credentials.
    diagnostic={"finish_reason":finish if finish in ("stop","length","content_filter","tool_calls","function_call") else "unknown"}
    for field in ("prompt_tokens","completion_tokens","total_tokens"):
        value=usage.get(field) if isinstance(usage,dict) else None
        diagnostic[field]=value if isinstance(value,int) and not isinstance(value,bool) and value>=0 else None
    diagnostic["prompt_chars"]=len(prompt)
    print("LLM_USAGE "+json.dumps(diagnostic),flush=True)
    with (OUT/"llm_usage.jsonl").open("a",encoding="utf-8") as stream:
        stream.write(json.dumps(diagnostic)+"\n")
    if finish=="length":
        raise ValueError("Model output truncated: finish_reason=length")
    content=choice["message"]["content"]
    if not isinstance(content,str):
        raise ValueError("Model returned no text")
    content=content.strip()
    if content.startswith("```"):
        content=re.sub(r"^\x60{3}(?:json)?\s*|\s*\x60{3}$","",content,flags=re.I)
    return json.loads(content)

def script(topic):
    entertainment=os.getenv("ENTERTAINMENT_MODE","false").lower()=="true"
    sections=[]
    section_checks=[]
    discovery_path = OUT / "discovery.json"
    brief = None
    research = {}
    if discovery_path.is_file():
        research = json.loads(discovery_path.read_text(encoding="utf-8")).get("research", {})
        if research.get("topic") == topic:
            brief_keys=("original_angle","research_questions")
            if entertainment:
                brief_keys+=("character_goal","story_conflict","ending_payoff","genre")
            brief={key:research.get(key) for key in brief_keys}
            if os.getenv("MANUAL_FULL_PIPELINE") == "true":
                brief["independent_source_notes"]=research.get("source_notes", [])
                brief["source_rule"]="Use only claims supported by the supplied notes; avoid unsupported details."
                # Keep checkpoint identity stable for already approved narration.
    audience = None
    if entertainment and brief is not None:
        brief["reference_pacing_summary"]=research.get("reference_pacing_summary",{})
    if entertainment:
        import entertainment_script
        import entertainment_audience
        audience=entertainment_audience.build(topic,
                    research if research.get("topic")==topic else {},llm,OUT)
    for i in range(5):
        previous=sections[-1] if sections else ""
        act_brief=brief
        if entertainment:
            act_brief={**(brief or {}),
                       "audience_context":entertainment_audience.for_act(audience,i+1)}
        identity=hashlib.sha256(json.dumps([topic, sections, act_brief, spoken_script.SCHEMA_VERSION, entertainment, os.getenv("EXPLAINER_MODE","false"),
                                             os.getenv("TARGET_WORDS_PER_ACT","265") if entertainment else None,
                                             entertainment_script.SCRIPT_POLICY_VERSION if entertainment else None],
                                       ensure_ascii=False).encode("utf-8")).hexdigest()
        cached=OUT/("section_%02d.json"%(i+1))
        data=None
        if cached.exists():
            try:
                candidate=json.loads(cached.read_text(encoding="utf-8"))
                narration=str(candidate.get("narration","")).strip()
                if (candidate.get("policy_version")==spoken_script.SCHEMA_VERSION
                        and candidate.get("source_digest")==identity
                        and spoken_script.section_is_clean(narration,opening=(i==0))
                        and (not entertainment or not entertainment_script.validate_act(narration,i+1))):
                    data=candidate
                    print("Reusing validated script section",i+1,flush=True)
            except (ValueError,OSError,TypeError,AttributeError):
                print("Ignoring incomplete script cache",i+1,flush=True)
        if data is None:
            if entertainment:
                import entertainment_script
                polished,check=entertainment_script.build_section(
                    topic,i+1,sections,llm,brief=act_brief)
            else:
                polished,check=spoken_script.build_section(
                    topic,i+1,previous,llm,brief=brief,prior_sections=sections)
            data={"narration":polished,
                  "policy_version":spoken_script.SCHEMA_VERSION,
                  "source_digest":identity,
                  "qa":check}
            cached.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
            episode_checkpoint.flush(force=True)
        sections.append(data["narration"].strip())
        section_checks.append(data.get("qa",{"cache_reused":True}))
        print("Written and validated",i+1,"/5",
              "words",len(sections[-1].split()),flush=True)
    words=len(" ".join(sections).split())
    if not 900<=words<=1750:
        raise ValueError("Unexpected script length: "+str(words))
    report=spoken_script.finalize_script(sections,OUT/"script_audit.json")
    report["entertainment_mode"]=entertainment
    report["section_checks"]=section_checks
    if entertainment:
        budget=5*entertainment_script.section_word_target()
        report["episode_word_budget"]={"target":budget,"actual":words,
            "difference":words-budget,"within_preferred_15_percent":abs(words-budget)<=budget*.15,
            "note":"word budget is advisory; measured TTS duration is the delivery check"}
    (OUT/"script_audit.json").write_text(
        json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
    result={"title":topic,"narration":" ".join(sections),"word_count":words,
            "editorial_status":"UNREVIEWED","script_audit":"script_audit.json"}
    (OUT/"script.json").write_text(json.dumps(result,indent=2,ensure_ascii=False),
                                   encoding="utf-8")
    return result

def segment(text,target=36):
    if os.getenv("EXPLAINER_MODE","false").lower()=="true":
        from explainer_editorial import sentence_beats
        return sentence_beats(text)
    sentences=[x.strip() for x in re.split(r"(?<=[.!?])\s+",text) if x.strip()]
    size=max(22,math.ceil(len(text.split())/max(1,target)))
    scenes=[]; group=[]
    for s in sentences:
        group.append(s)
        if len(" ".join(group).split())>=size:
            scenes.append(" ".join(group)); group=[]
    if group:
        if scenes and len(" ".join(group).split())<12: scenes[-1]+=" "+" ".join(group)
        else: scenes.append(" ".join(group))
    return scenes

def _cloud_image(prompt,i,topic="",narration="",fallback=False):
    style_block=standards.active_style_block()
    if style_block not in prompt:
        prompt=style_block+" "+prompt
    dest=WORK/("image_%03d.jpg"%i)
    provenance=dest.with_suffix(".source.json")
    provider=os.getenv("IMAGE_PROVIDER","cloudflare").lower()
    fingerprint=hashlib.sha256((prompt+"\\0"+provider).encode("utf-8")).hexdigest()
    if dest.exists() and dest.stat().st_size>1000 and provenance.exists():
        try:
            meta=json.loads(provenance.read_text(encoding="utf-8"))
            if (meta.get("fingerprint")==fingerprint
                    and meta.get("kind")=="generated_illustration"):
                return dest
        except (ValueError,OSError,TypeError):
            pass
    # A previous procedural card must NEVER be counted as a fresh AI image.
    dest.unlink(missing_ok=True)
    provenance.unlink(missing_ok=True)
    if fallback:
        return enh.local_fallback_card(topic,narration,i,dest)
    if os.getenv("IMAGE_PROVIDER","cloudflare").lower() in ("comfyui","hybrid"):
        import comfyui_optional
        try:
            path=comfyui_optional.generate_image(prompt,i,dest)
            provenance.write_text(json.dumps({
                "kind":"generated_illustration","provider":"comfyui",
                "fingerprint":fingerprint}),encoding="utf-8")
            return path
        except (OSError,ValueError,RuntimeError,requests.RequestException,TimeoutError) as error:
            if os.getenv("IMAGE_PROVIDER","cloudflare").lower()=="comfyui":
                raise
            print("ComfyUI unavailable; falling back to Cloudflare:",type(error).__name__,flush=True)
    account=os.environ["CLOUDFLARE_ACCOUNT_ID"];token=os.environ["CLOUDFLARE_API_TOKEN"]
    url="https://api.cloudflare.com/client/v4/accounts/"+account+"/ai/run/@cf/black-forest-labs/flux-1-schnell"
    payload=ic.schnell_payload(visual_prompting.provider_prompt(prompt,style_block),int(os.getenv("FLUX_SCHNELL_STEPS","6")))
    for attempt in range(3):
        try:
            ticket=ic.reserve_request(OUT,i,payload) if os.getenv("MANUAL_FULL_PIPELINE")=="true" else None
        except ic.RequestBudgetReached as exc:
            episode_checkpoint.flush(force=True)
            raise ImageQuotaExhausted(str(exc)) from exc
        try:
            r=requests.post(url,headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"},json=payload,timeout=110)
        except (requests.Timeout,requests.ConnectionError):
            if ticket:
                ic.record_result(ticket,"unknown_transport_outcome")
                episode_checkpoint.flush(force=True)
                kaggle_image.deferred("Image transport outcome unknown; avoid immediate duplicate request")
            if attempt==2:raise
            time.sleep(3*(2**attempt));continue
        if r.status_code>=400 and ic.safety_refused(r):
            if ticket:ic.record_result(ticket,"provider_safety_refusal")
            raise ic.PromptBlocked("Cloudflare rejected this prompt for safety; manual scene review required")
        if ticket and r.status_code>=400:ic.record_result(ticket,"HTTP_"+str(r.status_code))
        if enh.is_quota_response(r):
            try:
                rows=r.json().get("errors",[])
                detail="; ".join(str(x.get("code",""))+" "+str(x.get("message",""))[:220] for x in rows if isinstance(x,dict))
            except (ValueError,AttributeError,TypeError):
                detail=""
            for secret in (account,token):
                if secret:detail=detail.replace(secret,"[redacted]")
            detail=re.sub(r"https?://\S+","[url]",detail)
            print("Cloudflare quota/rate limit HTTP",r.status_code,detail or "no structured error",flush=True)
            raise ImageQuotaExhausted("Cloudflare free image quota or rate limit reached")
        if r.status_code in TRANSIENT and os.getenv("MANUAL_FULL_PIPELINE")=="true":
            raise ImageQuotaExhausted("Cloudflare image HTTP "+str(r.status_code))
        if r.status_code in TRANSIENT and attempt<2:
            time.sleep(3*(2**attempt));continue
        if r.status_code>=400:
            try:
                errors=r.json().get("errors",[])
                details="; ".join(str(x.get("code",""))+" "+str(x.get("message",""))[:250] for x in errors if isinstance(x,dict))
            except (ValueError,AttributeError,TypeError):details=""
            for secret in (account,token):
                if secret:details=details.replace(secret,"[redacted]")
            print("Cloudflare image HTTP",r.status_code,details,flush=True)
        if r.status_code>=400:
            from production_policy import provider_action
            action=provider_action(r.status_code)
            if action=="review_required":
                raise ic.ReviewPending("Provider rejected image request; inspect scene and request contract (HTTP %s)" % r.status_code)
            if action=="credentials_required":
                episode_checkpoint.flush(force=True)
                raise RuntimeError("Cloudflare credentials or access denied (HTTP %s)" % r.status_code)
        r.raise_for_status()
        break
    try:
        binary,size=ic.decode_image(r)
    except (ValueError,OSError) as exc:
        if ticket:ic.record_result(ticket,"invalid_output")
        episode_checkpoint.flush(force=True)
        raise ic.ReviewPending("Invalid generated image output; inspect provider response") from exc
    if ticket:ic.record_result(ticket,"success",size)
    with Image.open(io.BytesIO(binary)) as im:
        im.convert("RGB").save(dest,quality=91)
    provenance.write_text(json.dumps({
        "kind":"generated_illustration","provider":"cloudflare",
        "fingerprint":fingerprint,"generation_prompt":payload["prompt"],"steps":payload["steps"],"source_size":list(size)}),encoding="utf-8")
    return dest


_IMAGE_PLAN=[]
_CLOUD_BLOCKED=False

def _image_fingerprint(prompt):
    style=standards.active_style_block()
    if style not in prompt:prompt=style+" "+prompt
    return hashlib.sha256((prompt+"\\0"+os.getenv("IMAGE_PROVIDER","cloudflare").lower()).encode()).hexdigest()

def _has_image(prompt,index):
    path=WORK/("image_%03d.jpg"%index)
    meta=path.with_suffix(".source.json")
    if not path.is_file() or path.stat().st_size<1000 or not meta.is_file():return False
    try:
        data=json.loads(meta.read_text())
        return data.get("kind")=="generated_illustration" and data.get("fingerprint")==_image_fingerprint(prompt)
    except (ValueError,OSError):return False

def _store_kaggle(raw,prompt,index,model):
    path=WORK/("image_%03d.jpg"%index)
    with Image.open(io.BytesIO(raw)) as image:
        image.convert("RGB").save(path,quality=94)
    path.with_suffix(".source.json").write_text(json.dumps({"kind":"generated_illustration","provider":"kaggle-"+model,"fingerprint":_image_fingerprint(prompt)}))
    return path

def _gpu_image(prompt,index):
    model="klein" if os.getenv("MIGRATION_LANGUAGE")=="hi" else "zimage"
    kaggle_image.ensure_smoke(model)
    scope="long-"+episode_checkpoint.episode_id()
    request=OUT/"kaggle_image_batch.json"
    if request.exists():
        saved=json.loads(request.read_text())
        if saved.get("complete"):
            request.unlink()
    if request.exists():
        saved=json.loads(request.read_text())
        jobs=saved["jobs"]
        if saved.get("scope")!=scope or saved.get("model")!=model:
            raise RuntimeError("GPU image request belongs to another episode")
    else:
        if index<len(_IMAGE_PLAN) and prompt==_IMAGE_PLAN[index]["image_prompt"]:
            blocked_path=OUT/"blocked_image_prompts.json"
            blocked=json.loads(blocked_path.read_text()) if blocked_path.exists() else {}
            indices=[n for n in range(index,len(_IMAGE_PLAN)) if str(n) not in blocked and not _has_image(_IMAGE_PLAN[n]["image_prompt"],n)][:100]
            jobs=[{"id":"scene-"+str(n),"prompt":_IMAGE_PLAN[n]["image_prompt"],"seed":42+n,"index":n} for n in indices]
        else:
            jobs=[{"id":"scene-"+str(index),"prompt":prompt,"seed":42+index,"index":index}]
        request.write_text(json.dumps({"scope":scope,"model":model,"jobs":jobs},ensure_ascii=False))
        episode_checkpoint.flush(force=True)
    images,rows=kaggle_image.batch(jobs,model,"landscape",scope)
    for job in jobs:
        _store_kaggle(images[job["id"]],job["prompt"],job["index"],model)
    request.write_text(json.dumps({"scope":scope,"model":model,"jobs":jobs,"complete":True}))
    episode_checkpoint.flush(force=True)
    if _has_image(prompt,index):
        return WORK/("image_%03d.jpg"%index)
    return _gpu_image(prompt,index)

def image(prompt,i,topic="",narration="",fallback=False):
    global _CLOUD_BLOCKED
    if _has_image(prompt,i):return WORK/("image_%03d.jpg"%i)
    request=OUT/"kaggle_image_batch.json"
    # Re-probe the primary provider on every fresh attempt. A queued backup
    # request must not keep Cloudflare bypassed after its quota resets.
    if kaggle_image.enabled() and _CLOUD_BLOCKED:
        return _gpu_image(prompt,i)
    try:
        return _cloud_image(prompt,i,topic,narration,fallback)
    except (ImageQuotaExhausted, requests.ConnectionError, requests.Timeout) as exc:
        if not kaggle_image.enabled():
            kaggle_image.deferred("Cloudflare primary unavailable: "+str(exc))
        _CLOUD_BLOCKED=True
        print("Cloudflare temporarily unavailable; switching to asynchronous Kaggle image backup",flush=True)
        return _gpu_image(prompt,i)

class ImageQuotaExhausted(RuntimeError):
    """Signal nonfatal switch to local graphic rendering."""


def audio(scenes,spoken_scenes=None):
    import numpy as np
    import soundfile as sf
    from kokoro import KPipeline
    spoken_scenes=spoken_scenes or scenes
    if len(scenes)!=len(spoken_scenes):
        raise ValueError("English TTS scenes and display scenes differ")
    voice_name=os.getenv("ENGLISH_VOICE","af_heart")
    speed=float(os.getenv("ENGLISH_TTS_SPEED","1.0"))
    if not 0.7<=speed<=1.2:
        raise ValueError("TTS speed must be within 0.7-1.2")
    voice=None
    segments=[];durations=[]
    capture=os.getenv("ENTERTAINMENT_MODE","false").lower()=="true"
    if capture:
        import speech_timing
    word_events=[];viseme_events=[]
    for i,words in enumerate(spoken_scenes):
        file=WORK/("audio_%03d.wav"%i)
        key=audio_engine.fingerprint(words,"kokoro-0.9",voice_name,
                                      {"speed":speed,"sample_rate":24000})
        timing_path=file.with_suffix(".timing.json")
        if audio_engine.cached_audio(file,key) and (not capture or timing_path.exists()):
            samples,rate=sf.read(file,dtype="float32")
            timing=json.loads(timing_path.read_text(encoding="utf-8")) if capture else {}
        else:
            if voice is None:
                voice=KPipeline(lang_code="a")
            chunks=[]
            timing={"words":[],"visemes":[]}
            elapsed=0.0
            for result in voice(words,voice=voice_name,speed=speed):
                _,_,chunk=result
                chunks.append(chunk)
                if capture:
                    seconds=len(chunk)/24000
                    events=speech_timing.kokoro_events(
                        result,getattr(getattr(voice,"model",None),"vocab",{}),seconds)
                    for field in ("words","visemes"):
                        timing[field].extend(speech_timing.shift_events(
                            events[field],elapsed,elapsed+seconds))
                    elapsed+=seconds
            if not chunks:raise RuntimeError("Kokoro returned silence")
            samples=np.concatenate(chunks);rate=24000
            sf.write(file,samples,rate)
            if capture:
                timing_path.write_text(json.dumps(timing,ensure_ascii=False),encoding="utf-8")
            audio_engine.mark_cached(file,key,"kokoro-0.9",voice_name)
        episode_checkpoint.flush()
        if rate!=24000:raise RuntimeError("Unexpected Kokoro audio rate")
        pause=np.zeros(7200 if os.getenv("EXPLAINER_MODE","false").lower()=="true" else 3600,dtype=np.float32)
        segments.extend([samples,pause])
        if capture:
            offset=sum(durations)
            word_events.extend(speech_timing.shift_events(timing.get("words",[]),offset,offset+len(samples)/24000))
            viseme_events.extend(speech_timing.shift_events(timing.get("visemes",[]),offset,offset+len(samples)/24000))
        durations.append((len(samples)+len(pause))/24000)
        print("English narration",i+1,"/",len(spoken_scenes),flush=True)
    target=OUT/"narration.wav"
    sf.write(target,np.concatenate(segments),24000)
    if capture:
        speech_timing.save(OUT/"speech_timing_en.json",word_events,viseme_events,
                           "kokoro predicted durations",sum(durations))
    return target,durations

def clip(src,i,seconds,language="en",edit=None):
    cfg=standards.policy()
    fps=cfg["fps"]
    width,height=cfg["width"],cfg["height"]
    dest=WORK/("clip_%s_%03d.mp4"%(language,i))
    clip_stamp=dest.with_suffix(".mp4.cache.json")
    key=hashlib.sha256(json.dumps([episode_checkpoint.sha(src),seconds,language,edit,cfg,"contain-v1"],sort_keys=True).encode()).hexdigest()
    if dest.exists() and dest.stat().st_size>1000 and clip_stamp.exists():
        try:
            if json.loads(clip_stamp.read_text()).get("key")==key:return dest
        except (ValueError,OSError):pass
    prepared=WORK/("prepared_%03d.jpg"%i)
    edit=edit or {"camera":"push_in","overlay_type":"none","overlay_text":""}
    decorated=WORK/("overlay_%s_%03d.png"%(language,i))
    with Image.open(src) as im:
        visual_prompting.frame_landscape(im,(width*2,height*2)).save(prepared,quality=91)
    frames=max(1,round(seconds*fps))
    vf=editor.camera_filter(edit.get("camera","push_in"),frames,
                           fps=fps,size=(width,height))+(
        ",scale=in_range=full:out_range=limited,format=yuv420p,"
        "setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709")
    cfg_name="delivery" if width>=1920 else "draft"
    cmd=["ffmpeg","-hide_banner","-loglevel","error","-y",
         "-loop","1","-framerate",str(fps),"-i",str(prepared)]
    if edit.get("overlay_type", "none") != "none":
        editor.overlay_image(prepared, edit, decorated, transparent_size=(width, height))
        cmd += ["-loop","1","-framerate",str(fps),"-i",str(decorated),
                "-filter_complex_threads", "1", "-filter_complex",
                f"[0:v]{vf}[art];[1:v]format=rgba,fade=t=in:st=0:d=0.35:alpha=1[label];"
                "[art][label]overlay=0:0,setsar=1[out]", "-map", "[out]"]
    else:
        cmd += ["-vf", vf+",setsar=1"]
    cmd += ["-frames:v", str(frames)]
    cmd+=profiles.export_video_args(fps,cfg_name)+["-an",str(dest)]
    subprocess.run(cmd,check=True)
    clip_stamp.write_text(json.dumps({"key":key}))
    episode_checkpoint.flush()
    return dest

def render_language(images,durations,voice_path,language,edits,motion=None):
    images,durations,edits=shot_density.expand_shots(images,durations,edits,
        max_shot_seconds=float(os.getenv("MAX_SHOT_SECONDS","8")))
    if os.getenv("VIDEO_RENDERER", "ffmpeg").lower()=="hyperframes":
        shot_density.write_plan(OUT,language,images,durations,edits)
        import hyperframes_renderer
        return hyperframes_renderer.render_hyperframes(
            images,durations,edits,voice_path,OUT/("documentary_"+language+".mp4"),
            "Historical Documentary",OUT/("hyperframes_"+language))
    clips=[]
    speech_energy=None
    mouth_shapes=[]
    motion_metrics=[]
    if os.getenv("ENABLE_STICKMAN_PILOT","false").lower()=="true":
        import speech_actor
        speech_energy=speech_actor.voice_activity(voice_path)
        timing_file=OUT/f"speech_timing_{language}.json"
        if timing_file.exists():
            import speech_timing
            timing=json.loads(timing_file.read_text(encoding="utf-8"))
            mouth_shapes=speech_timing.mouth_frames(timing.get("visemes",[]),sum(durations))
    motion = motion or {}
    selected = kaggle_motion.select_shots(edits, motion)
    for i,(pic,seconds) in enumerate(zip(images,durations)):
        shot = edits[i]
        scene = shot["source_scene"]
        if selected.get(scene) == i:
            rendered = WORK / f"motion_{language}_{i:03d}.mp4"
            if kaggle_motion.render(motion[scene], rendered, seconds, standards.policy()):
                clips.append(rendered)
                shot.update(source_asset=str(motion[scene]), motion_model=kaggle_motion.MODEL)
                print("Rendered native motion", language, i+1, flush=True)
                continue
        rendered=clip(pic,i,seconds,language,shot)
        if os.getenv("ENABLE_STICKMAN_PILOT","false").lower()=="true":
            import speech_actor
            actor_clip=WORK/(f"actor_{language}_{i:03d}.mp4")
            shot["language"]=language
            shot["animated_stage"]=os.getenv("ENTERTAINMENT_MODE","false").lower()=="true"
            if shot["animated_stage"]:
                import animated_stage
                shot["stage_set"]=animated_stage.choose_set(shot)
                shot["stage_motion_verified"]=animated_stage.verified(shot)
            # Audio energy drives mouth; scene action drives limb gestures.
            # Phoneme-level alignment and independent background animation remain unverified.
            speech_actor.composite(
                rendered,actor_clip,seconds,
                WORK/(f"actor_frames_{language}_{i:03d}"),
                energies=speech_energy,mouth_shapes=mouth_shapes,start_seconds=shot["start_seconds"],
                side="right" if scene%2 else "left",
                action=speech_actor.action_for_shot(shot),shot=shot)
            rendered=actor_clip
            import performance_media
            metric=performance_media.rendered_motion(rendered)
            shot["decoded_motion"]=metric
            if metric.get("black_frame_fraction",0)>.1 or metric.get("longest_near_freeze_seconds",0)>=2:
                raise RuntimeError(f"Decoded animation QA rejected {language} shot {i+1}")
            import scene_rig
            shot["rigged_prop"]=speech_actor.prop_for_shot(shot)
            shot["rendered_interaction"]=scene_rig.interaction_for(shot)
            shot["rendered_emphasis"]=scene_rig.emphasis_for(shot)
            motion_metrics.append(metric)
        clips.append(rendered)
        print("Rendered",language,i+1,"/",len(images),flush=True)
    shot_density.write_plan(OUT,language,images,durations,edits)
    concat=WORK/("concat_"+language+".txt")
    concat.write_text("".join("file '"+c.name+"'\n" for c in clips))
    result=OUT/("documentary_"+language+".mp4")
    if os.getenv("ENTERTAINMENT_MODE","false").lower()=="true":
        import performance_media
        voice_path,cue_count=performance_media.add_sound_cues(
            voice_path,edits,WORK/f"sfx_{language}.wav")
        (OUT/f"performance_{language}.json").write_text(json.dumps({
            "sound_cues_mixed":cue_count,"decoded_shots":motion_metrics,
            "motion_measurement":"decoded frame variation; includes camera movement"
        },indent=2),encoding="utf-8")
    subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y",
        "-f","concat","-safe","0","-i",str(concat),"-i",str(voice_path),
        "-c:v","copy","-c:a","aac","-b:a","160k","-shortest",
        "-movflags","+faststart",str(result)],check=True)
    if result.stat().st_size<50000:raise RuntimeError("Video file too small")
    standards.validate_video(result,sum(durations))
    return result


def one_minute_voice(path, durations):
    """Fit measured narration and its scene timing to the preview runtime."""
    factor = sum(durations) / 60
    if not 0.75 <= factor <= 1.25:
        raise ValueError("Preview narration is too far from one minute for natural retiming")
    target = path.with_name(path.stem + "_60s.wav")
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(path),
         "-af", f"atempo={factor:.9f},apad", "-t", "60", str(target)],
        check=True,
    )
    return target, [seconds / factor for seconds in durations]


def short_preview_script():
    """Original narration for the independently researched Roman concrete preview."""
    scenes = [
        "A crack in a Roman wall might have brought its own repair material with it. The clue was hiding in plain sight.",
        "At the ancient town of Privernum, researchers looked closely at white specks embedded in the mortar.",
        "Those specks were rich in lime. The team found evidence that the builders may have mixed quicklime directly into the mortar.",
        "That mixing method leaves pockets of reactive calcium. Now picture a crack passing through one of those pockets.",
        "Water seeps in. It carries calcium into the opening, where new minerals can form and fill part of the gap.",
        "The researchers tested that idea on modern samples inspired by the old recipe. They cracked the samples and ran water through them.",
        "In the lime rich mix, the gap sealed during the test. The comparison sample kept leaking.",
        "That experiment suggests a way to build smaller repairs into the material itself. A tiny white speck can change what happens after a crack forms.",
    ]
    result = {"title": "How Roman mortar could seal cracks", "narration": " ".join(scenes),
              "source": "https://doi.org/10.1126/sciadv.add1602",
              "editorial_status": "UNREVIEWED"}
    (OUT / "script.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    (OUT / "script_audit.json").write_text(
        json.dumps(spoken_script.audit(result["narration"], opening=True), indent=2),
        encoding="utf-8",
    )
    return scenes


def main():
    if os.getenv("PUBLISH","false").lower()=="true":
        raise RuntimeError("Publishing blocked pending historical and image review")
    # Fail before narration/image API spending on unsupported pilot routes.
    if os.getenv("ENTERTAINMENT_MODE","false").lower()=="true":
        if os.getenv("VIDEO_RENDERER","ffmpeg").lower()!="ffmpeg":
            raise RuntimeError("Entertainment stickman animation requires VIDEO_RENDERER=ffmpeg; HyperFrames does not composite the actor yet")
        if os.getenv("DOCUMENTARY_ONE_MINUTE")=="true":
            raise RuntimeError("The one-minute Roman documentary preview is not an entertainment pilot; use Daily production with trial_upload=true")
    short_preview = os.getenv("DOCUMENTARY_ONE_MINUTE") == "true"
    if short_preview:
        topic = "How Roman mortar could seal cracks"
        scenes = short_preview_script()
    else:
        topic = os.environ.get("DOCUMENTARY_TOPIC") or random.choice(TOPICS)
        data = script(topic)
        scenes = segment(data["narration"], int(os.getenv("TARGET_SCENES", "36")))
    if len(scenes)>int(os.getenv("MAX_IMAGE_REQUESTS","45")):
        raise ValueError("Image scene budget exceeded")
    cfg=standards.policy()
    entertainment=os.getenv("ENTERTAINMENT_MODE","false").lower()=="true"
    if entertainment:
        import entertainment_direction as direction
        discovery=OUT/"discovery.json"
        try:
            info=json.loads(discovery.read_text(encoding="utf-8")) if discovery.exists() else {}
            genre=str(info.get("research",{}).get("genre",""))
        except (ValueError,OSError,AttributeError,TypeError):
            genre=""
        plan=direction.plan_visuals(
            topic,scenes,llm,OUT,
            style=os.getenv("ENTERTAINMENT_VISUAL_STYLE","auto"),genre=genre)
        edits=direction.plan_edit(plan,OUT)
    else:
        bible=enh.master_profile(topic,llm,OUT)
        plan=enh.plan_visuals(topic,scenes,bible,llm,OUT)
        if os.getenv("EXPLAINER_MODE","false").lower()=="true":
            from explainer_editorial import edit_decisions
            edits=edit_decisions(scenes)
            (OUT/"edit_decisions.json").write_text(json.dumps(edits,ensure_ascii=False,indent=2))
        else:
            edits=editor.plan_edit(topic,scenes,plan,llm,OUT)
    standards.validate_storyboard(plan,len(scenes))
    (OUT/"scene_plan.json").write_text(json.dumps(plan,ensure_ascii=False,indent=2))
    # Pass the same grounded subject/action into any renderer's shot JSON.
    edits=[{**entry,"subject":plan[i]["subject"],
            "single_action":plan[i]["single_action"],
            "style_id":plan[i].get("entertainment_style","handpainted-history-2d-v1")}
           for i,entry in enumerate(edits)]
    episode_checkpoint.flush(force=True)
    # Audio FIRST: duration and spoken language drive the shot timeline.
    selected=os.getenv("MIGRATION_LANGUAGE") if os.getenv("MANUAL_FULL_PIPELINE")=="true" and not entertainment and not short_preview else None
    tracks={}
    measured_caption_paths={}
    english_lengths=[]
    if selected!="hi":
        english_manifest=spoken_script.narration_manifest(
            scenes,OUT/"narration_plan_en.json",lang="en")
        english_spoken=[row["spoken_text"] for row in english_manifest]
        if entertainment:
            import performance_media
            en_groups=performance_media.phrase_plan(scenes)
            en_flat=[part.replace("\n"," ") for group in en_groups for part in group]
            en_spoken=[spoken_script.normalize_spoken(part,lang="en") for part in en_flat]
            english_audio,en_phrase_lengths=audio(en_flat,spoken_scenes=en_spoken)
            measured_caption_paths["en"],english_lengths=performance_media.measured_captions(
                en_groups,en_phrase_lengths,OUT/"captions_en.srt")
        else:
            english_audio,english_lengths=audio(scenes,spoken_scenes=english_spoken)
        if short_preview:
            english_audio, english_lengths = one_minute_voice(english_audio, english_lengths)
        tracks["en"] = (scenes, english_audio, english_lengths)
    if not short_preview and selected!="en":
        hindi_scenes = enh.translate_scenes(scenes, llm, OUT)
        spoken_script.narration_manifest(hindi_scenes, OUT / "narration_plan_hi.json", lang="hi")
        if entertainment:
            hi_groups=performance_media.phrase_plan(hindi_scenes)
            hi_flat=[part.replace("\n"," ") for group in hi_groups for part in group]
            hindi_audio,hi_phrase_lengths=enh.hindi_audio_with_durations(hi_flat,WORK,OUT,capture_words=True)
            measured_caption_paths["hi"],hindi_lengths=performance_media.measured_captions(
                hi_groups,hi_phrase_lengths,OUT/"captions_hi.srt")
        else:
            hindi_audio,hindi_lengths=enh.hindi_audio_with_durations(hindi_scenes,WORK,OUT)
        tracks["hi"] = (hindi_scenes, hindi_audio, hindi_lengths)
    episode_checkpoint.flush(force=True)
    caption_files = {
        lang: measured_caption_paths.get(lang) or captioning.save_srt(lines, lengths, OUT / f"captions_{lang}.srt")
        for lang, (lines, _, lengths) in tracks.items()
    }
    caption_qa={
        lang:captioning.validate_srt(path,sum(tracks[lang][2]))
        for lang,path in caption_files.items()
    }
    if entertainment:
        for metrics in caption_qa.values():
            metrics["timing"]="measured synthesized phrase durations; not word-aligned"
    global _IMAGE_PLAN
    _IMAGE_PLAN=plan
    generated_scenes=set()
    images=[];fallback_mode=False;fallback_count=0;source_credits=[];seen_sources=set()
    pending=[]
    blocked_file=OUT/"blocked_image_prompts.json"
    blocked=json.loads(blocked_file.read_text()) if blocked_file.exists() else {}
    if os.getenv("MANUAL_FULL_PIPELINE")=="true" and os.getenv("MIGRATION_LANGUAGE")=="hi" and episode_checkpoint.episode_id()=="46165198531":
        blocked.setdefault("16",{"reason":"Prior provider safety refusal; manual review required","scene":16})
        blocked_file.write_text(json.dumps(blocked))
    import video1_asset_recovery as asset_recovery
    for i,entry in enumerate(plan):
        if asset_recovery.enabled():
            from manual_pipeline import review_long_image
            path=WORK/("image_%03d.jpg"%i)
            accepted=False
            if path.is_file() and str(i) not in blocked:
                try:accepted=review_long_image(path,entry,i,OUT,len(plan))
                except ic.ReviewPending:pass
            if not accepted:
                # Previously refused prompts are not resubmitted to any provider.
                # Reuse only an independently reviewed existing depiction.
                path=asset_recovery.choose_existing(OUT,plan,i)
            if path is None:
                pending.append(i)
                images.append(None)
                print("ASSET_ONLY unresolved scene",i,flush=True)
            else:
                images.append(path)
                generated_scenes.add(i)
            episode_checkpoint.flush()
            continue
        try:
            if str(i) in blocked:
                raise ic.PromptBlocked("Previously refused scene requires manual review")
            if fallback_mode:
                path=None
            else:
                original_prompt=entry["image_prompt"]
                if os.getenv("MANUAL_FULL_PIPELINE") == "true":
                    from manual_pipeline import review_long_image
                    audit=OUT/"manual_image_review.json"
                    prior=json.loads(audit.read_text()).get(str(i),{}) if audit.exists() else {}
                    path=image(original_prompt,i,topic,entry["narration"])
                    accepted=review_long_image(path,entry,i,OUT,len(plan))
                    for attempt in range(2):
                        if accepted:break
                        failure=json.loads(audit.read_text()).get(str(i),{})
                        episode_checkpoint.flush(force=True)
                        feedback=list(failure.get("issues",[]))
                        for record in failure.get("attempt_history",[])[-3:]:
                            for issue in record.get("issues",[]):
                                if issue not in feedback:feedback.append(issue)
                        repaired=visual_prompting.repair_prompt(entry,feedback,llm)
                        path.unlink(missing_ok=True)
                        path.with_suffix(".source.json").unlink(missing_ok=True)
                        path=image(repaired,i,topic,entry["narration"])
                        meta=path.with_suffix(".source.json")
                        source=json.loads(meta.read_text())
                        source["generation_fingerprint"]=source.get("fingerprint")
                        source["fingerprint"]=_image_fingerprint(original_prompt)
                        source["prompt_revision"]="feedback-v2"
                        meta.write_text(json.dumps(source))
                        accepted=review_long_image(path,entry,i,OUT,len(plan))
                    if not accepted:
                        pending.append(i)
                        (OUT/"pending_visuals.json").write_text(json.dumps({"indices":pending}))
                        episode_checkpoint.flush(force=True)
                        images.append(None)
                        print("Deferred failed illustration",i,"; continuing independent scenes",flush=True)
                        continue
                else:
                    path=image(original_prompt,i,topic,entry["narration"])
        except (ic.PromptBlocked,ic.ReviewPending) as exc:
            if isinstance(exc,ic.PromptBlocked):
                blocked[str(i)]={"reason":str(exc),"scene":i,"prompt_sha256":_image_fingerprint(entry["image_prompt"])}
                blocked_file.write_text(json.dumps(blocked))
            pending.append(i)
            (OUT/"pending_visuals.json").write_text(json.dumps({"indices":pending}))
            episode_checkpoint.flush(force=True)
            images.append(None)
            print("Deferred scene without further generation",i,str(exc),flush=True)
            continue
        except kaggle_image.RetryLater:
            episode_checkpoint.flush(force=True)
            raise
        except ImageQuotaExhausted:
            if os.getenv("EXPLAINER_MODE","false").lower()=="true":
                raise RuntimeError("Explainer image quota exhausted; preserve checkpoint, do not replace sentence art with unrelated media")
            fallback_mode=True
            print("Image quota reached. Trying properly attributed free media before local graphics.",flush=True)
            path=None
        if path is not None:
            generated_scenes.add(i)
        if path is None:
            # Archives first, optionally free stock. Never present sourced media as an AI reconstruction.
            target=WORK/("image_%03d.jpg"%i)
            # Search for the actual depicted subject first, not the
            # generic beginning of the episode title.
            subject_query=(entry.get("subject","")+" "+entry.get("single_action","")).strip()
            path,source=free_media.source_image(
                subject_query or topic,i,target,seen_sources)
            if path is not None:
                source_credits.append({"scene":i+1,**source})
            else:
                path=enh.local_fallback_card(topic,entry["narration"],i,target)
                fallback_count+=1
        images.append(path)
        episode_checkpoint.flush()
        print("Visual",i+1,"/",len(plan),flush=True)
    if pending:
        episode_checkpoint.flush(force=True)
        from production_policy import ReviewRequired
        raise ReviewRequired("Unresolved material visual defects; preserved progress for scenes: "+str(pending))
    (OUT/"pending_visuals.json").write_text(json.dumps({"indices":[]}))
    episode_checkpoint.flush(force=True)
    (OUT/"media_credits.json").write_text(json.dumps(source_credits,ensure_ascii=False,indent=2))
    for pic in images:
        standards.validate_source_image(pic)
    visual_mix=standards.visual_source_quality(
        len(images),len(generated_scenes),len(source_credits),fallback_count,
        max_fallback_fraction=float(os.getenv("MAX_PROCEDURAL_FRACTION","0.40")))
    (OUT/"visual_source_report.json").write_text(
        json.dumps(visual_mix,indent=2),encoding="utf-8")
    if os.getenv("EXPLAINER_MODE","false").lower()=="true" and len(generated_scenes)!=len(scenes):
        raise RuntimeError("Explainer requires an original illustration for each sentence beat")
    if (os.getenv("REQUIRE_VISUAL_SOURCE_GATE","false").lower()=="true"
            and not visual_mix["passes_source_mix_gate"]):
        raise RuntimeError(
            "Visual quality gate blocked this episode: "+
            str(visual_mix["procedural_backup_cards"])+"/"+str(len(images))+
            " scenes use plain backup cards. Supply a working image provider, "
            "license-safe archival images or a compatible motion source. "
            "No low-quality episode will be marked READY."
        )
    motion = {}
    if (os.getenv("ENABLE_KAGGLE_MOTION") == "true"
            and os.getenv("VIDEO_RENDERER", "ffmpeg").lower() == "ffmpeg"):
        eligible = []
        for _, _, lengths in tracks.values():
            _, _, shots = shot_density.expand_shots(images, lengths, edits)
            eligible.append(kaggle_motion.select_shots(shots, generated_scenes))
        scenes_for_motion = kaggle_motion.spread_scenes(set.intersection(*(set(selection) for selection in eligible)))
        motion = kaggle_motion.generate(images, plan, scenes_for_motion, WORK / "kaggle-motion")
    videos = {lang: render_language(images, lengths, voice, lang, edits, motion)
              for lang, (_, voice, lengths) in tracks.items()}
    motion_shots = {
        lang: sum("motion_model" in shot for shot in
                  json.loads((OUT / f"shot_plan_{lang}.json").read_text())["shots"])
        for lang in tracks
    }
    if os.getenv("ENTERTAINMENT_MODE","false").lower()=="true":
        # Report only objectively established capabilities; never mark the
        # full no-slideshow requirement passed from a blinking host alone.
        import animated_environment
        from speech_actor import action_for_shot
        planned_shots=json.loads((OUT/"shot_plan_en.json").read_text())["shots"]
        world_motion=all(animated_environment.motion_verified(shot) for shot in planned_shots)
        distinct_actions=sorted({action_for_shot(shot) for shot in planned_shots})
        evidence={
            "character_rig_animated":os.getenv("ENABLE_STICKMAN_PILOT","false").lower()=="true",
            "speech_amplitude_reactive_mouth":os.getenv("ENABLE_STICKMAN_PILOT","false").lower()=="true",
            "phoneme_aligned_mouth":False,
            "environment_animation_verified":world_motion and bool(planned_shots),
            "scene_interactions_verified":False,
            "procedural_prop_interactions":sum(bool(shot.get("rigged_prop")) for shot in planned_shots),
            "hindi_predicted_visemes":len(json.loads((OUT/"speech_timing_hi.json").read_text(encoding="utf-8")).get("visemes",[])) if (OUT/"speech_timing_hi.json").exists() else 0,
            "english_predicted_visemes":len(json.loads((OUT/"speech_timing_en.json").read_text(encoding="utf-8")).get("visemes",[])) if (OUT/"speech_timing_en.json").exists() else 0,
            "physical_rig_shots":sum(shot.get("rendered_interaction","none")!="none" for shot in planned_shots),
            "rendered_caption_emphasis_shots":sum(bool(shot.get("rendered_emphasis")) for shot in planned_shots),
            "decoded_motion_metrics_available":all("decoded_motion" in shot for shot in planned_shots),
            "all_scenes_have_independent_motion":False,
            "all_english_shots_use_animated_stage":bool(planned_shots) and all(
                shot.get("animated_stage") and shot.get("stage_motion_verified") for shot in planned_shots),
            "environment_effects":["rain","snow","embers","sparks","leaves","dust"],
            "actor_actions":distinct_actions,
            "shots_checked":len(planned_shots),
            "note":"Procedural animated sets replace background stills in entertainment shots. Scene specificity and full film quality remain unreviewed; strict gate stays closed."
        }
        (OUT/"animation_evidence.json").write_text(
            json.dumps(evidence,indent=2),encoding="utf-8")
    language_names = {"en": "english", "hi": "hindi"}
    audio_master_report = {language_names[lang]: audio_engine.master(video)
                           for lang, video in videos.items()}
    (OUT / "audio_master_report.json").write_text(
        json.dumps(audio_master_report, ensure_ascii=False, indent=2), encoding="utf-8")
    burned = os.getenv("BURN_SUBTITLES", "false").lower() == "true"
    if burned:
        for lang, video in videos.items():
            captioning.burn_into_video(video, caption_files[lang])
    qa = {language_names[lang]: standards.validate_video(
        video, sum(tracks[lang][2]), cfg,
        require_mastered=os.getenv("AUDIO_MASTERING", "true").lower() != "false")
        for lang, video in videos.items()}
    packaging = youtube_package.create_pack(
        topic, images, english_lengths if "en" in tracks else None, tracks["hi"][2] if "hi" in tracks else None,
        OUT, credits=source_credits, opening={lang: track[0][0] for lang, track in tracks.items()})
    quality={"policy":cfg,**qa,
             "youtube_packaging":{"status":"generated_unreviewed",
                                  "languages":list(packaging),
                                  "thumbnail_candidates_each":3},
             "captions":caption_qa,"audio_mastering":audio_master_report,
             "requires_human_fact_review":True,"requires_human_visual_review":True,
             "captions_are_word_aligned":False,
             "captions_burned_in":burned,
             "i2v_generation_used":any(motion_shots.values()),
             "i2v_shots":motion_shots,
             "visual_source_mix":visual_mix}
    (OUT/"quality_report.json").write_text(json.dumps(quality,ensure_ascii=False,indent=2))
    report={"topic":topic,"scenes":len(scenes),"english_audio_seconds":round(sum(english_lengths),1),
            "local_fallback_scenes":fallback_count,"editor_agent":"Mercury JSON storyboard",
            "stock_or_archive_images":len(source_credits),"target_max_shot_seconds":cfg["max_shot_seconds"],
            "target_shots_per_minute":cfg["target_shots_per_minute"],
            "quality_report":"quality_report.json",
            "editorial_status":"UNREVIEWED","image_status":"artistic reconstructions",
            "hindi_alignment":"measured synthesized utterance durations (not forced alignment)",
            "hindi_tts":"online Edge TTS unofficial service; may fail or change"}
    if os.getenv("EXPLAINER_MODE","false").lower()=="true":
        report.update({"editorial_mode":"sentence_ink_explainer","sentence_beats":len(scenes),"pause_seconds":0.30,"native_motion_requested":False,"alignment":"measured utterance boundaries, frame-rounded; not word-aligned","visual_review_verified":False})
    if entertainment:
        autopilot_file=OUT/"entertainment_autopilot.json"
        if autopilot_file.exists():
            auto_plan=json.loads(autopilot_file.read_text(encoding="utf-8"))
            report["target_duration_seconds"]=auto_plan["target_duration_seconds"]
            report["reference_duration_seconds"]=auto_plan.get("reference_duration_seconds")
            report["source_reference_id"]=auto_plan.get("reference_video_id")
            report["automated_story_style"]=auto_plan["entertainment_visual_style"]
            report["english_target_deviation_seconds"]=round(
                sum(english_lengths)-auto_plan["target_duration_seconds"],1)
    for lang, video in videos.items():
        report[f"video_{lang}"] = video.name
        report[f"{language_names[lang]}_audio_seconds"] = round(sum(tracks[lang][2]), 1)
    (OUT/"render_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print("PREVIEWS READY", *videos.values(), flush=True)


if __name__=="__main__":
    try:
        episode_checkpoint.start()
        main()
    finally:
        episode_checkpoint.flush(force=True)
