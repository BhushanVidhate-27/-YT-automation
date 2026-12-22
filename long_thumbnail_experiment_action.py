"""GitHub Actions entry point for safe thumbnail experiment preparation."""
import json
import os
from pathlib import Path

from PIL import Image, ImageDraw
from long_thumbnail_experiments import ANGLES, pack, record, write
from long_thumbnail_art_provider import generate_pack

ROOT=Path(os.getenv("THUMBNAIL_AB_WORK","thumbnail-experiment"))
LEDGER=Path("feedback/long-thumbnails")
OP=os.getenv("THUMBNAIL_AB_OPERATION","fixture")
RAW=os.getenv("THUMBNAIL_AB_PAYLOAD","")
if len(RAW.encode())>12_000:
    raise SystemExit("Payload exceeds 12 KB")

def synthetic_fixture():
    originals=ROOT/"fixture-art"
    originals.mkdir()
    for j,style in enumerate(ANGLES):
        image=Image.new("RGB",(768,512),("#1f3045","#523d30","#174248")[j])
        d=ImageDraw.Draw(image)
        if j==0:
            d.polygon([(90,359),(678,90),(681,486),(311,470)],fill="#e78a62")
            d.ellipse((431,46,707,346),fill="#dfc170")
        elif j==1:
            d.line([(340,39),(720,478),(85,370)], fill="#fbdda1",width=83)
            d.rectangle((432,200,648,477),fill="#7997c8")
        else:
            d.ellipse((70,63,500,462),fill="#edcd96")
            d.polygon([(750,50),(425,480),(761,443)],fill="#973954")
        image.save(originals/(style+".jpg"),quality=95)
    spec={"channel_id":"UC"+"f"*22,"lang":"hi","title":"Synthetic thumbnail workflow test",
          "label":"एक साथी?","art_brief":"Synthetic fixture artwork, not a real video's evidence.",
          "comment":"कौन सा चित्र बेहतर लगता है?"}
    pack(spec,ROOT/"studio-pack",LEDGER,art_dir=originals)
    example=json.loads((ROOT/"studio-pack"/"result-template.json").read_text(encoding="utf-8"))
    example.update(video_id="fixtureAB01",status="inconclusive",winner=None,
                   watch_time_share={"A":34,"B":33,"C":33})
    result=ROOT/"fixture-result.json"
    write(result,example)
    record(ROOT/"studio-pack"/"manifest.json",result,LEDGER,ROOT/"fixture-import")
    result_recommendation=json.loads((ROOT/"fixture-import"/"recommendation.json").read_text())
    assert result_recommendation["primary"]=="control" and sum(result_recommendation["official_wins"].values())==0
    (ROOT/"studio-pack"/"FIXTURE-ONLY.txt").write_text("Synthetic dry run. Do not publish these slides or import synthetic results into the real ledger.\n")

def main():
    ROOT.mkdir(exist_ok=False)
    if OP=="fixture":
        synthetic_fixture()
    elif OP in ("generate","pack-art"):
        brief=json.loads(RAW)
        if OP=="generate":
            if brief.get("lang")!=os.getenv("THUMBNAIL_AB_LANGUAGE"):
                raise SystemExit("Brief lang must match the selected credentials")
            generate_pack(brief,ROOT/"studio-pack",LEDGER)
        else:
            pack(brief,ROOT/"studio-pack",LEDGER,art_dir=Path("thumbnail-ab-input-art"))
    elif OP=="import-result":
        report=ROOT/"studio-result.json"
        write(report,json.loads(RAW))
        record(Path("thumbnail-ab-input-pack/manifest.json"),report,LEDGER,ROOT/"reviewed-import")
    else:
        raise SystemExit("Unsupported operation")
    print("Thumbnail experiment artifact prepared. No YouTube settings or publication were changed.")
if __name__=="__main__":
    main()
