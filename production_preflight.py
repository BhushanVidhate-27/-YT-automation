"""Read-only configuration and OAuth preflight before expensive documentary rendering.

Uses only the Python standard library. No model inference, paid image generation,
Drive writes, YouTube uploads, or public publishing. Never log credential bytes.
"""
import argparse
import json
import os
import urllib.error
import urllib.parse
import urllib.request

REQUIRED=("MODEL_BASE_URL","MODEL_API_KEY","MODEL_NAME",
          "YOUTUBE_CLIENT_ID","YOUTUBE_CLIENT_SECRET","YOUTUBE_REFRESH_TOKEN",
          "GOOGLE_CLIENT_ID","GOOGLE_CLIENT_SECRET",
          "GOOGLE_DRIVE_REFRESH_TOKEN","GOOGLE_DRIVE_FOLDER_ID")


class PreflightError(RuntimeError):
    pass


def validate_environment(env=None):
    env=os.environ if env is None else env
    missing=[key for key in REQUIRED if not str(env.get(key,"")).strip()]
    if missing:
        raise PreflightError("Missing GitHub secrets/variables: "+", ".join(missing))
    base=urllib.parse.urlparse(str(env["MODEL_BASE_URL"]).strip())
    if base.scheme!="https" or not base.netloc:
        raise PreflightError("MODEL_BASE_URL must be a valid HTTPS endpoint")
    provider=env.get("IMAGE_PROVIDER","cloudflare").lower()
    if provider not in ("cloudflare","comfyui","hybrid"):
        raise PreflightError("Unknown IMAGE_PROVIDER")
    if provider in ("cloudflare","hybrid"):
        for key in ("CLOUDFLARE_ACCOUNT_ID","CLOUDFLARE_API_TOKEN"):
            if not env.get(key):
                raise PreflightError("IMAGE_PROVIDER requires "+key)
    if provider in ("comfyui","hybrid"):
        for key in ("COMFYUI_URL","COMFYUI_WORKFLOW_JSON"):
            if not env.get(key):
                raise PreflightError("ComfyUI image provider requires "+key)
    ident=str(env["GOOGLE_DRIVE_FOLDER_ID"])
    if not ident or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for c in ident):
        raise PreflightError("Invalid GOOGLE_DRIVE_FOLDER_ID")
    return {"config":"OK","provider":provider,
            "drive_folder_configured":True,
            "private_upload_requested":str(env.get("ENABLE_PRIVATE_UPLOAD","false")).lower()=="true"}


def api_request(url,method="GET",data=None,headers=None):
    request=urllib.request.Request(url,data=data,headers=headers or {},method=method)
    try:
        with urllib.request.urlopen(request,timeout=20) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        try:
            body=json.loads(error.read(2048).decode("utf-8","replace"))
            detail=body.get("error_description") or (
                body.get("error",{}).get("message")
                if isinstance(body.get("error"),dict) else body.get("error"))
        except (ValueError,UnicodeError):
            detail="Remote API returned an error"
        # Error strings can include raw user-supplied data. Do not log them.
        raise PreflightError("Google API authentication/access failure (HTTP "+str(error.code)+
              "). Verify the OAuth client, refresh token, API enablement and scopes.") from None
    except (urllib.error.URLError,TimeoutError) as error:
        raise PreflightError("Google API network request failed; retry after checking connectivity") from error


def refresh_token(client_id,client_secret,token):
    data=urllib.parse.urlencode({
        "client_id":client_id,"client_secret":client_secret,
        "refresh_token":token,"grant_type":"refresh_token"
    }).encode("utf-8")
    result=api_request("https://oauth2.googleapis.com/token",method="POST",data=data,
                       headers={"Content-Type":"application/x-www-form-urlencoded"})
    if not result.get("access_token"):
        raise PreflightError("OAuth refresh succeeded without access token")
    return result


def verify_remote(env=None):
    env=os.environ if env is None else env
    validate_environment(env)
    drive=refresh_token(env["GOOGLE_CLIENT_ID"],env["GOOGLE_CLIENT_SECRET"],
                        env["GOOGLE_DRIVE_REFRESH_TOKEN"])
    youtube=refresh_token(env["YOUTUBE_CLIENT_ID"],env["YOUTUBE_CLIENT_SECRET"],
                          env["YOUTUBE_REFRESH_TOKEN"])
    scopes=set(str(youtube.get("scope","")).split())
    # Google may omit scope in the token response. Only reject when it
    # explicitly supplies a scope list missing required permissions.
    if scopes and not (scopes & {"https://www.googleapis.com/auth/youtube.readonly",
                               "https://www.googleapis.com/auth/youtube.force-ssl",
                               "https://www.googleapis.com/auth/youtube"}):
        raise PreflightError("YouTube token missing read scope for discovery/recovery")
    if scopes and not (scopes & {"https://www.googleapis.com/auth/youtube.upload",
                               "https://www.googleapis.com/auth/youtube"}):
        raise PreflightError("YouTube token missing upload scope")
    folder=urllib.parse.quote(env["GOOGLE_DRIVE_FOLDER_ID"],safe="")
    drive_data=api_request("https://www.googleapis.com/drive/v3/files/"+folder+
        "?fields=id%2CmimeType%2Ctrashed",
        headers={"Authorization":"Bearer "+drive["access_token"]})
    if (drive_data.get("mimeType")!="application/vnd.google-apps.folder"
            or drive_data.get("trashed")):
        raise PreflightError("GOOGLE_DRIVE_FOLDER_ID is not an accessible, active folder")
    yt=api_request("https://www.googleapis.com/youtube/v3/channels?part=id&mine=true",
                   headers={"Authorization":"Bearer "+youtube["access_token"]})
    if not yt.get("items"):
        raise PreflightError("YouTube OAuth grant has no accessible channel")
    return {"drive_oauth":"OK","drive_folder":"OK","youtube_oauth":"OK",
            "youtube_channel":"OK",
            "note":"Read-only checks passed; video generation and uploads still require live tests"}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--live",action="store_true",
                        help="Refresh OAuth and issue read-only Drive and YouTube requests")
    args=parser.parse_args()
    try:
        data=verify_remote() if args.live else validate_environment()
    except PreflightError as error:
        raise SystemExit("Production preflight failed: "+str(error)) from None
    print(json.dumps(data,indent=2))


if __name__=="__main__":
    main()
