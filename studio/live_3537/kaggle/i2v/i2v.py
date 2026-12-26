# Kaggle (T4 x2): smoke test of LTX-Video 0.9.8 13B distilled (Lightricks, Israel), nf4.
import subprocess, sys, time, gc, traceback
subprocess.run([sys.executable,"-m","pip","install","-q","-U","diffusers","transformers","accelerate","bitsandbytes","sentencepiece","protobuf","imageio","imageio-ffmpeg"],check=True)
import torch, numpy as np
from diffusers import LTXConditionPipeline, LTXLatentUpsamplePipeline, LTXVideoTransformer3DModel, BitsAndBytesConfig as DB
from transformers import T5EncoderModel, BitsAndBytesConfig as TB
from diffusers.utils import export_to_video
R="Lightricks/LTX-Video-0.9.8-13B-distilled"
T=time.time(); log=lambda *a:print(f"[{time.time()-T:.0f}s]",*a,flush=True)
te=T5EncoderModel.from_pretrained(R,subfolder="text_encoder",torch_dtype=torch.float16,quantization_config=TB(load_in_8bit=True),device_map={"":1}); log("te")
P="A real silverback gorilla in a navy business suit and yellow necktie bursts through a white office wall toward the camera, roaring, plaster chunks and dust flying, papers in the air. Photorealistic live-action film."
for DT in (torch.bfloat16,torch.float16):
    try:
        tr=LTXVideoTransformer3DModel.from_pretrained(R,subfolder="transformer",torch_dtype=DT,quantization_config=DB(load_in_4bit=True,bnb_4bit_quant_type="nf4",bnb_4bit_compute_dtype=DT),device_map={"":0}); log("tr",DT,torch.cuda.memory_allocated(0)/1e9)
        pipe=LTXConditionPipeline.from_pretrained(R,transformer=tr,text_encoder=None,torch_dtype=DT); pipe.vae.to("cuda:0"); pipe.vae.enable_tiling()
        tok=pipe.tokenizer(P,padding="max_length",max_length=256,truncation=True,return_tensors="pt").to("cuda:1")
        with torch.no_grad(): pe=te(tok.input_ids,attention_mask=tok.attention_mask)[0].to("cuda:0",DT)
        am=tok.attention_mask.to("cuda:0")
        up=LTXLatentUpsamplePipeline.from_pretrained("a-r-r-o-w/LTX-0.9.8-Latent-Upsampler",vae=pipe.vae,torch_dtype=DT); up.latent_upsampler.to("cuda:0")
        kw=dict(prompt_embeds=pe,prompt_attention_mask=am,negative_prompt_embeds=pe,negative_prompt_attention_mask=am,num_frames=97,guidance_scale=1.0,decode_timestep=0.05,decode_noise_scale=0.025,image_cond_noise_scale=0.0)
        lat=pipe(width=480,height=832,timesteps=[1000,993,987,981,975,909,725,0.03],generator=torch.Generator().manual_seed(1),output_type="latent",**kw).frames; log("stage1",DT,torch.isnan(lat).any().item())
        lat2=up(latents=lat,adain_factor=1.0,tone_map_compression_ratio=0.6,output_type="latent").frames; log("up",lat2.shape)
        v=pipe(width=960,height=1664,denoise_strength=0.999,timesteps=[1000,909,725,421,0],latents=lat2,generator=torch.Generator().manual_seed(1),output_type="np",**kw).frames[0]; log("stage2",v.shape,np.isnan(v).any(),torch.cuda.max_memory_allocated(0)/1e9)
        export_to_video(list(v),f"/kaggle/working/test_{str(DT)[6:]}.mp4",fps=24); log("saved"); 
        if not np.isnan(v).any(): break
    except Exception: traceback.print_exc()
    tr=pipe=up=None; gc.collect(); torch.cuda.empty_cache()
