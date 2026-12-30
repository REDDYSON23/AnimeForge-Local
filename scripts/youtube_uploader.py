import argparse
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from modules.director import parse_storyboard
from modules.uploader import upload_youtube

def main():
    p=argparse.ArgumentParser(description="Explicit online YouTube upload")
    p.add_argument("video")
    p.add_argument("storyboard")
    p.add_argument("--privacy",choices=["unlisted","private","public"],default="unlisted")
    p.add_argument("--confirm-upload",action="store_true")
    p.add_argument("--made-for-kids",choices=["yes","no"],required=True)
    args=p.parse_args()
    print(upload_youtube(args.video,parse_storyboard(Path(args.storyboard).read_text(encoding="utf-8")),args.confirm_upload,args.privacy,args.made_for_kids=="yes"))
if __name__=="__main__":
    main()
