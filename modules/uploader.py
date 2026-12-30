"""Explicit online-only upload, never invoked by local rendering."""
import os
from pathlib import Path
from modules.validators import Storyboard

def upload_youtube(video,board:Storyboard,confirmed=False,privacy="unlisted",made_for_kids=None):
    if not confirmed:
        raise ValueError("Explicit confirmation is required before a YouTube upload.")
    if os.getenv("YOUTUBE_UPLOAD_ENABLED","false").lower()!="true":
        raise RuntimeError("Set YOUTUBE_UPLOAD_ENABLED=true in .env before uploading.")
    if made_for_kids is None:
        raise ValueError("Specify whether the video is made for kids before uploading.")
    if privacy not in {"unlisted","private","public"}:
        raise ValueError("Invalid privacy setting.")
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    scopes=["https://www.googleapis.com/auth/youtube.upload"]
    secret=Path(os.getenv("YOUTUBE_CLIENT_SECRETS","client_secrets.json"))
    token=Path(os.getenv("YOUTUBE_TOKEN","token.json"))
    creds=Credentials.from_authorized_user_file(str(token),scopes) if token.exists() else None
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    if not creds or not creds.valid:
        if not secret.is_file():
            raise RuntimeError("Download desktop OAuth client credentials from Google Cloud Console.")
        creds=InstalledAppFlow.from_client_secrets_file(str(secret),scopes).run_local_server(port=0)
    token.write_text(creds.to_json(),encoding="utf-8")
    try:
        token.chmod(0o600)
    except OSError:
        pass
    youtube=build("youtube","v3",credentials=creds,cache_discovery=False)
    description=(board.description+"\n"+" ".join("#"+t.lstrip("#").replace(" ","") for t in board.hashtags))[:5000]
    request=youtube.videos().insert(part="snippet,status",body={"snippet":{"title":board.title,"description":description,
          "tags":[s.lstrip("#") for s in board.hashtags],"categoryId":"1"},"status":{"privacyStatus":privacy,"selfDeclaredMadeForKids":bool(made_for_kids)}},
          media_body=MediaFileUpload(str(video),mimetype="video/mp4",resumable=True,chunksize=8*1024*1024))
    response=None
    while response is None:
        _,response=request.next_chunk(num_retries=3)
    return "https://youtu.be/"+response["id"]
