# Kaggle (T4 x2): animate every FLUX still with LTX-Video 0.9.8 13B distilled (Lightricks, Israel), nf4, one worker per GPU.
import subprocess, sys, time, gc, os, glob, json, traceback
T=time.time(); BUDGET=6*3600
def log(*a): print(f"[{time.time()-T:.0f}s]",*a,flush=True)
R="Lightricks/LTX-Video-0.9.8-13B-distilled"; W="/kaggle/working"
if len(sys.argv)<2 or sys.argv[1]!="worker":
    subprocess.run([sys.executable,"-m","pip","install","-q","-U","diffusers","transformers","accelerate","bitsandbytes","sentencepiece","protobuf","imageio","imageio-ffmpeg"],check=True)
    M=json.loads(r'''__MOTION__''')
    stills=glob.glob("/kaggle/input/**/*_[0-9]*.jpg",recursive=True); log(len(stills),"stills",stills[:2]); assert stills
    import torch
    from transformers import T5EncoderModel, AutoTokenizer, BitsAndBytesConfig as TB
    te=T5EncoderModel.from_pretrained(R,subfolder="text_encoder",dtype=torch.float16,quantization_config=TB(load_in_8bit=True),device_map={"":0})
    tk=AutoTokenizer.from_pretrained(R,subfolder="tokenizer"); E={}
    for k,p in M.items():
        t=tk(p+" Photorealistic live-action film, natural light, realistic fur and skin.",padding="max_length",max_length=256,truncation=True,return_tensors="pt").to("cuda:0")
        with torch.no_grad(): E[k]=(te(t.input_ids,attention_mask=t.attention_mask)[0].float().cpu(),t.attention_mask.cpu())
    torch.save(E,"/tmp/emb.pt"); log("embeds",any(torch.isnan(v[0]).any().item() for v in E.values()))
    jobs=[]
    for f in stills:
        k,s=os.path.basename(f)[:-4].rsplit("_",1)
        if k in M: jobs.append((int(s),k,f))
    jobs.sort(); json.dump(jobs,open("/tmp/jobs.json","w")); del te; gc.collect(); torch.cuda.empty_cache()
    from huggingface_hub import snapshot_download
    snapshot_download(R,allow_patterns=["transformer/*","vae/*","scheduler/*","model_index.json"])
    src=globals().get("__file__") or sys.argv[0]; open("/tmp/w.py","w").write(open(src).read())
    ps=[]
    for g in range(torch.cuda.device_count()):
        ps.append(subprocess.Popen([sys.executable,"/tmp/w.py","worker",str(g),str(torch.cuda.device_count())],env={**os.environ,"CUDA_VISIBLE_DEVICES":str(g),"PYTORCH_CUDA_ALLOC_CONF":"expandable_segments:True"}))
    log("exit codes",[p.wait() for p in ps]); print(os.listdir(W)); sys.exit(0)

import torch, numpy as np, fcntl
from PIL import Image
from diffusers import LTXConditionPipeline, LTXLatentUpsamplePipeline, LTXVideoTransformer3DModel, AutoencoderKLLTXVideo, BitsAndBytesConfig as DB
from diffusers.pipelines.ltx.pipeline_ltx_condition import LTXVideoCondition
from diffusers.utils import export_to_video
g,n=int(sys.argv[2]),int(sys.argv[3]); E=torch.load("/tmp/emb.pt"); jobs=json.load(open("/tmp/jobs.json"))[g::n]; D="cuda:0"
def load(DT):
    with open("/tmp/lock","w") as l:   # one loader at a time: CPU RAM is limited
        fcntl.flock(l,fcntl.LOCK_EX)
        tr=LTXVideoTransformer3DModel.from_pretrained(R,subfolder="transformer",torch_dtype=DT,quantization_config=DB(load_in_4bit=True,bnb_4bit_quant_type="nf4",bnb_4bit_compute_dtype=DT),device_map={"":0})
        vae=AutoencoderKLLTXVideo.from_pretrained(R,subfolder="vae",torch_dtype=torch.float32).to(D); vae.enable_tiling()
        pipe=LTXConditionPipeline.from_pretrained(R,transformer=tr,vae=vae,text_encoder=None,tokenizer=None)
        pipe.set_progress_bar_config(disable=True)
        up=None
        try:
            up=LTXLatentUpsamplePipeline.from_pretrained("Lightricks/ltxv-spatial-upscaler-0.9.7",vae=vae,torch_dtype=torch.float32); up.latent_upsampler.to(D)
        except Exception as e: log("no upscaler",repr(e)[:300])
    log(g,"loaded",DT,torch.cuda.memory_allocated()/1e9); return pipe,up,vae
@torch.no_grad()
def decode(pipe,vae,lat,gen):
    z=pipe._denormalize_latents(lat.float(),vae.latents_mean,vae.latents_std,vae.config.scaling_factor)
    ts=None
    if vae.config.timestep_conditioning:
        z=(1-0.025)*z+0.025*torch.randn_like(z); ts=torch.tensor([0.05],device=D)
    v=vae.decode(z,ts,return_dict=False)[0]
    return pipe.video_processor.postprocess_video(v,output_type="np")[0]
class Bad(Exception): pass
def run(pipe,up,vae,DT,s,k,f):
    im=Image.open(f).convert("RGB"); pe,am=E[k]; N=121 if k=="g_chest" else 97; gen=torch.Generator().manual_seed(s)
    kw=dict(prompt_embeds=pe.to(D,DT),prompt_attention_mask=am.to(D),num_frames=N,frame_rate=24,guidance_scale=1.0,image_cond_noise_scale=0.0,output_type="latent",generator=gen)
    c=lambda:[LTXVideoCondition(image=im,frame_index=0)]
    a,b=(384,672) if up else (576,1024)
    lat=pipe(conditions=c(),width=a,height=b,timesteps=[1000,993,987,981,975,909,725,0.03],**kw).frames
    if torch.isnan(lat).any(): raise Bad("nan")
    log(g,k,s,"stage1"); 
    if up:
        try:
            l2=up(latents=lat,adain_factor=1.0,output_type="latent").frames; torch.cuda.empty_cache()
            l2=pipe(conditions=c(),width=768,height=1344,denoise_strength=0.999,timesteps=[1000,909,725,421,0],latents=l2,**kw).frames
            if torch.isnan(l2).any(): raise ValueError("nan stage2")
            lat=l2; log(g,k,s,"stage2")
        except Exception as e: log(g,k,s,"stage2 failed",repr(e)[:300])
    torch.cuda.empty_cache(); v=decode(pipe,vae,lat,gen)
    export_to_video(list(v),f"{W}/{k}_{s}.mp4",fps=24,quality=9); log(g,k,s,"SAVED",v.shape,torch.cuda.max_memory_allocated()/1e9)
DT=torch.float16; pipe,up,vae=load(DT)
for s,k,f in jobs:
    if time.time()-T>BUDGET: log("budget"); break
    for _ in range(2):
        try: run(pipe,up,vae,DT,s,k,f); break
        except Bad:
            if DT==torch.bfloat16: log(g,k,"nan in bf16"); break
            log(g,"nan in fp16 -> bf16"); del pipe,up,vae; gc.collect(); torch.cuda.empty_cache(); DT=torch.bfloat16; pipe,up,vae=load(DT)
        except Exception: traceback.print_exc(); torch.cuda.empty_cache(); break
