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
    n=torch.cuda.device_count(); env=lambda g:{**os.environ,"CUDA_VISIBLE_DEVICES":str(g),"PYTORCH_CUDA_ALLOC_CONF":"expandable_segments:True"}
    # one phase = one set of models on the GPU; each phase is a fresh process, so its memory is fully returned
    for ph in ("stage1","upsample","stage2","decode"):
        ps=[subprocess.Popen([sys.executable,"/tmp/w.py","worker",str(g),str(n),ph,str(T)],env=env(g)) for g in range(n)]
        log(ph,"exit codes",[p.wait() for p in ps],len(glob.glob(f"{W}/*.s1.pt")),len(glob.glob("/tmp/*.up.pt")),len(glob.glob(f"{W}/*.s2.pt")),len(glob.glob(f"{W}/*.mp4")))
    sys.exit(0)

import torch, numpy as np, fcntl
from PIL import Image
from diffusers import LTXConditionPipeline, LTXLatentUpsamplePipeline, LTXVideoTransformer3DModel, AutoencoderKLLTXVideo, BitsAndBytesConfig as DB
from diffusers.pipelines.ltx.pipeline_ltx_condition import LTXVideoCondition
from diffusers.utils import export_to_video
g,n,PH,T=int(sys.argv[2]),int(sys.argv[3]),sys.argv[4],float(sys.argv[5]); E=torch.load("/tmp/emb.pt"); jobs=json.load(open("/tmp/jobs.json"))[g::n]; D="cuda:0"; DT=torch.float16
mem=lambda:f"{torch.cuda.memory_allocated()/1e9:.1f}/{torch.cuda.max_memory_allocated()/1e9:.1f}GB"
def path(k,s,e): return f"{W if e!='up' else '/tmp'}/{k}_{s}.{e}.pt"
vae=AutoencoderKLLTXVideo.from_pretrained(R,subfolder="vae",torch_dtype=torch.float32)
if PH.startswith("stage"):
    vae.encoder.to(D)      # the decoder stays on the CPU: only the still is encoded here
    for x in ("latents_mean","latents_std"): setattr(vae,x,getattr(vae,x).to(D))
    with open("/tmp/lock","w") as l:   # one loader at a time: CPU RAM is limited
        fcntl.flock(l,fcntl.LOCK_EX)
        tr=LTXVideoTransformer3DModel.from_pretrained(R,subfolder="transformer",torch_dtype=DT,quantization_config=DB(load_in_4bit=True,bnb_4bit_quant_type="nf4",bnb_4bit_compute_dtype=DT),device_map={"":0})
    pipe=LTXConditionPipeline.from_pretrained(R,transformer=tr,vae=vae,text_encoder=None,tokenizer=None); pipe.set_progress_bar_config(disable=True)
elif PH=="upsample":
    vae.encoder=None; vae.decoder=None; vae.to(D)
    from diffusers.pipelines.ltx.modeling_latent_upsampler import LTXLatentUpsamplerModel
    U="Lightricks/ltxv-spatial-upscaler-0.9.7"; m=LTXLatentUpsamplerModel.from_pretrained(U,subfolder="latent_upsampler",torch_dtype=torch.float32).to(D)
else:
    vae.encoder=None; vae.to(D)
    from diffusers.video_processor import VideoProcessor
    vp=VideoProcessor(vae_scale_factor=32)
log(g,PH,"loaded",mem())
C=lambda x:x.view(1,-1,1,1,1).float().to(D)
def denorm(z): return z.float()*C(vae.latents_std)/vae.config.scaling_factor+C(vae.latents_mean)
def norm(z): return (z-C(vae.latents_mean))*vae.config.scaling_factor/C(vae.latents_std)
def gen_kw(s,k,f):
    pe,am=E[k]; return dict(conditions=[LTXVideoCondition(image=Image.open(f).convert("RGB"),frame_index=0)],prompt_embeds=pe.to(D,DT),prompt_attention_mask=am.to(D),num_frames=121 if k=="g_chest" else 97,frame_rate=24,guidance_scale=1.0,image_cond_noise_scale=0.0,output_type="latent",generator=torch.Generator().manual_seed(s))
def save(x,k,s,e):
    if torch.isnan(x).any(): raise ValueError("nan")
    torch.save(x.half().cpu(),path(k,s,e))
def one(s,k,f):
    if PH=="stage1": save(pipe(width=384,height=672,timesteps=[1000,993,987,981,975,909,725,0.03],**gen_kw(s,k,f)).frames,k,s,"s1")
    elif PH=="upsample":
        z=denorm(torch.load(path(k,s,"s1")).to(D)); u=norm(m(z)); r=norm(z)
        sd,mu=[t(dim=(2,3,4),keepdim=True) for t in (r.std,r.mean)]; sd2,mu2=[t(dim=(2,3,4),keepdim=True) for t in (u.std,u.mean)]   # AdaIN to the low-res look
        save((u-mu2)/sd2*sd+mu,k,s,"up")
    elif PH=="stage2": save(pipe(width=768,height=1344,denoise_strength=0.999,timesteps=[1000,909,725,421,0],latents=torch.load(path(k,s,"up")).to(D,DT),**gen_kw(s,k,f)).frames,k,s,"s2")
    else:
        e=next(e for e in ("s2","up","s1") if os.path.exists(path(k,s,e))); z=denorm(torch.load(path(k,s,e)).to(D)); ts=None
        if vae.config.timestep_conditioning: z=0.975*z+0.025*torch.randn_like(z); ts=torch.tensor([0.05],device=D)
        v=None
        for t in (512,384,256):
            vae.enable_tiling(tile_sample_min_height=t,tile_sample_min_width=t,tile_sample_stride_height=t-96,tile_sample_stride_width=t-96)
            try: v=vae.decode(z,ts,return_dict=False)[0]
            except torch.OutOfMemoryError: log(g,"tile",t,"too big")
            if v is not None: break
            gc.collect(); torch.cuda.empty_cache()
        v=vp.postprocess_video(v.cpu(),output_type="np")[0]; export_to_video(list(v),f"{W}/{k}_{s}.mp4",fps=24,quality=9); log("from",e,v.shape)
bad=0
for s,k,f in jobs:
    if time.time()-T>BUDGET: log("budget"); break
    try:
        with torch.no_grad(): one(s,k,f)
        log(g,PH,k,s,"ok",mem()); bad=0
    except Exception:
        traceback.print_exc(); bad+=1
        if bad==3: log(g,PH,"three failures in a row, stopping this phase"); break
    gc.collect(); torch.cuda.empty_cache()
