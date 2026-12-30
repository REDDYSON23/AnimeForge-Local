from contextlib import ExitStack
import os
import time
import httpx
from modules.settings import local_url, OFFLINE
from modules.project_manager import output_file
from modules.media import emit

def remote_render(prompt,start,end,backend,aspect,seconds,fps,seed,steps,cfg,motion,camera,negative,quantization,offload,review,progress=None):
    if OFFLINE:
        raise ValueError("Remote GPU requires DEPLOYMENT_MODE=cloud and OFFLINE_MODE=false.")
    address=local_url(os.getenv("REMOTE_BACKEND_URL",""))
    token=os.getenv("REMOTE_BACKEND_TOKEN","")
    if not token:
        raise ValueError("Configure REMOTE_BACKEND_TOKEN.")
    if not address.startswith("https://") and not address.startswith("http://127.0.0.1:"):
        raise ValueError("Use an HTTPS backend URL for external connections.")
    payload={"prompt":prompt,"backend":backend,"aspect":aspect,"seconds":seconds,"fps":fps,"seed":seed,"steps":steps,"cfg":cfg,"motion":motion,"camera":camera,"negative":negative,"quantization":quantization,"offload":offload,"license_review":str(bool(review)).lower()}
    with httpx.Client(timeout=180,headers={"Authorization":"Bearer "+token},follow_redirects=False) as client,ExitStack() as stack:
        files={}
        for key,path in [("start",start),("end",end)]:
            if path:
                files[key]=stack.enter_context(open(path,"rb"))
        response=client.post(address+"/render",data=payload,files=files)
        response.raise_for_status()
        jid=response.json()["job_id"]
        deadline=time.monotonic()+7200
        while time.monotonic()<deadline:
            response=client.get(address+f"/jobs/{jid}");response.raise_for_status()
            job=response.json()
            emit(progress,job["progress"],job["message"])
            if job["state"]=="completed":
                path=output_file("remote",".mp4")
                with client.stream("GET",address+f"/jobs/{jid}/result") as download:
                    download.raise_for_status()
                    with path.open("wb") as f:
                        for chunk in download.iter_bytes():
                            f.write(chunk)
                return str(path)
            if job["state"] in {"failed","cancelled"}:
                raise RuntimeError(job["message"])
            time.sleep(3)
        raise TimeoutError("Remote job still running; inspect the remote backend.")
