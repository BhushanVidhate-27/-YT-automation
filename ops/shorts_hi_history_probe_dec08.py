import json,os,re
from cartoon_fiction import validate_lock
from drive_handoff import drive_client, list_children, download_json
from youtube_uploader import youtube_client

s=drive_client(); root=os.environ["GOOGLE_DRIVE_FOLDER_ID"]; dirs=list_children(s,root)
folders={}; dup=set()
for row in dirs:
 if row.get("mimeType")!="application/vnd.google-apps.folder":continue
 name=row["name"]
 if name in folders:dup.add(name)
 folders[name]=row["id"]

yt=youtube_client()
rows=yt.channels().list(part="id,contentDetails",mine=True).execute().get("items",[])
assert [x["id"] for x in rows]==[os.environ["EXPECTED_YOUTUBE_CHANNEL_ID"]],"YouTube channel mismatch"
playlist=rows[0]["contentDetails"]["relatedPlaylists"]["uploads"]
vids=[]; token=None; visited=set()
while True:
 r=yt.playlistItems().list(part="contentDetails",playlistId=playlist,maxResults=50,pageToken=token).execute()
 vids.extend(i["contentDetails"]["videoId"] for i in r.get("items",[]) if i.get("contentDetails",{}).get("videoId"))
 token=r.get("nextPageToken")
 if not token:break
 assert token not in visited and len(visited)<40,"Incomplete YouTube channel inventory"
 visited.add(token)
def normalized(t):return " ".join(re.findall(r"\w+",t.casefold()))
markers=set(); titles=set(); complete=True
uniq=sorted(set(vids))
for i in range(0,len(uniq),50):
 ids=uniq[i:i+50]
 rr=yt.videos().list(part="snippet,status",id=",".join(ids)).execute().get("items",[])
 complete &= set(ids)=={x["id"] for x in rr}
 for video in rr:
  snippet=video["snippet"]
  assert snippet.get("channelId")==os.environ["EXPECTED_YOUTUBE_CHANNEL_ID"]
  markers.update(re.findall(r"YT-AUTO-EPISODE:[A-Za-z0-9_-]+:(?:en|hi)",snippet.get("description","")))
  titles.add(normalized(snippet.get("title","")))

count={}; pending=[]
for name,folder in sorted(folders.items()):
 if not re.fullmatch(r"bilingual_short_\d+",name) or name in dup:continue
 run_id=name.rsplit("_",1)[1]
 plans=list_children(s,folder,"SHORTS_PLAN.json")
 if len(plans)!=1:continue
 plan=download_json(s,plans[0]["id"])
 b=plan.get("brief",{}); topic=b.get("catalog_id",""); script=plan.get("scripts",{}).get("hi",{})
 if not re.fullmatch(r"pdf-ancient-topic-\d\d",topic):continue
 count[topic]=count.get(topic,0)+1
 if str(plan.get("run_id"))!=run_id:continue
 ready=list_children(s,folder,"SHORTS_READY.json")
 manual="manual-hs-"+run_id
 if manual in dup:continue
 state=set()
 if manual in folders:
  state={x["name"] for x in list_children(s,folders[manual])}
 drive_risk=any(x in state for x in ("manual_published.json","manual_upload_intent.json","manual_delivery.json"))
 marker_risk=any(m.endswith(":hi") and re.search(r"(?:^|[-:])"+run_id+r":hi$",m) for m in markers)
 title=normalized(str(script.get("title","")))
 if complete and title and title not in titles and not marker_risk and not drive_risk and len(ready)<=1:
  try:
   validate_lock(b,plan["scripts"])
  except (ValueError,KeyError,TypeError):
   continue
  pending.append({"run_id":run_id,"topic":topic,"ready":bool(ready)})
print("PROBE_RESULT "+json.dumps({"inventory_complete":complete,"videos_count":len(uniq),"topic_plan_counts":count,"candidate_ids_needing_manual_title_review":[x for x in pending if count[x["topic"]]==1]},sort_keys=True))
