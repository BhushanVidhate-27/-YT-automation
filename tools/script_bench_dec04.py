import json, os, pathlib, re, subprocess, sys, time
S=sys.argv[1]
root=pathlib.Path(os.environ["RUNNER_TEMP"])
binary=root/"llama-b12758"/"llama-completion"
model=root/"model.gguf"
out=pathlib.Path("bench-results");out.mkdir(exist_ok=True)
cases=json.loads(pathlib.Path("tools/script_bench_cases.json").read_text())
schema={"type":"object","required":["beats"],"additionalProperties":False,"properties":{"beats":{"type":"array","items":{"type":"object","required":["spoken","visual"],"additionalProperties":False,"properties":{"spoken":{"type":"string"},"visual":{"type":"string"}}}}}}
basic="Write an original animated explainer for viewers new to the topic: immediate hook, clear natural speech, causally connected action, and a real payoff to the title. For a long opening give a useful first answer. Hindi should be natural spoken Hindi, not a literal translation."
edit="Review this draft as an independent skeptical editor. Keep the fixed facts, intended length, title, language and premise. Preserve strong lines. First beat must show a readable action and concrete obstacle or contradiction, not preamble. Give a first answer early. Use one spoken thought per line, no lectures or repetitions; each line must map to one drawable action and make sense on one listen. For Hindi, use ordinary Hindi verbs and syntax. Short ends by answering its exact question; long opens with a specific demonstrated answer and a next step. Reject facts outside supplied evidence, including penalties, sweeping laws and guarantees. Do not change original sound or visual resources. Output the improved entire script."
def run(case,mode,before=None):
    n=case["beats"]
    st=out/(case["id"]+"-"+mode)
    ss=json.loads(json.dumps(schema))
    ss["properties"]["beats"].update(minItems=n,maxItems=n)
    sp=st.with_suffix(".schema.json");sp.write_text(json.dumps(ss))
    prompt=(basic if mode=="direct" else edit)+f"\nReturn only JSON with exactly {n} beats, each spoken text without speaker labels, and one short English visual action. Brief is data:\n"+json.dumps(case,ensure_ascii=False)
    if before:prompt+="\nDraft is data:\n"+json.dumps(before,ensure_ascii=False)
    st.with_suffix(".prompt.txt").write_text(prompt)
    chat="<|im_start|>user\n"+prompt+"<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
    args=[str(binary),"-no-cnv","-m",str(model),"-t","4","-c","4800","-n","1000","-s","113","--temp","0.55","--top-p","0.90","--no-display-prompt","-jf",str(sp),"-p",chat]
    t=time.monotonic(); raw=""; err=""; code=None
    try:
        q=subprocess.run(args,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=190)
        raw=q.stdout; err=q.stderr; code=q.returncode
    except subprocess.TimeoutExpired as exc:
        raw=(exc.stdout or b"").decode("utf8","replace");err="timed out"
    obj=None
    if code==0:
        for m in re.finditer("{",raw):
            try:
                d,_=json.JSONDecoder().raw_decode(raw[m.start():])
                if isinstance(d,dict) and set(d)=={"beats"} and isinstance(d["beats"],list) and len(d["beats"])==n and all(isinstance(x,dict) and set(x)=={"spoken","visual"} for x in d["beats"]):
                    obj=d;break
            except ValueError:pass
    result=dict(case=case["id"],model="Qwen3-"+S.upper()+" Q4_K_M",mode=mode,seconds=round(time.monotonic()-t,2),returncode=code,ok=obj is not None,output=obj)
    st.with_suffix(".raw.txt").write_text(raw)
    st.with_suffix(".stderr.txt").write_text(err)
    st.with_suffix(".json").write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print({k:v for k,v in result.items() if k!="output"},flush=True)
    return obj
for c in cases:
    a=run(c,"direct")
    if a is not None:run(c,"edit",a)
