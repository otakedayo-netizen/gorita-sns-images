# Kaggle (T4): photoreal keyframes with FLUX.1-schnell (Apache 2.0, Black Forest Labs, Germany).
import json, os, subprocess, sys, time, gc
subprocess.run([sys.executable,"-m","pip","install","-q","-U","diffusers","transformers","accelerate","bitsandbytes","sentencepiece","protobuf"],check=True)
import torch
from huggingface_hub import snapshot_download
from diffusers import FluxPipeline, FluxTransformer2DModel, BitsAndBytesConfig as DB
from transformers import T5EncoderModel, BitsAndBytesConfig as TB
p=snapshot_download("unsloth/FLUX.1-schnell",allow_patterns=["model_index.json","scheduler/*","text_encoder/*","text_encoder_2/*","tokenizer/*","tokenizer_2/*","transformer/*","vae/*"])
DT=torch.float16
tr=FluxTransformer2DModel.from_pretrained(p,subfolder="transformer",torch_dtype=DT,quantization_config=DB(load_in_4bit=True,bnb_4bit_quant_type="nf4",bnb_4bit_compute_dtype=DT))
te=T5EncoderModel.from_pretrained(p,subfolder="text_encoder_2",torch_dtype=DT,quantization_config=TB(load_in_8bit=True))
pipe=FluxPipeline.from_pretrained(p,transformer=tr,text_encoder_2=te,torch_dtype=DT); pipe.enable_model_cpu_offload(); pipe.vae.enable_tiling()
G="a real adult silverback gorilla with dark black fur, wearing a well-fitted navy blue business suit, white shirt and bright yellow necktie"
S="Photorealistic live-action movie still, shot on a cinema camera, natural skin and fur detail, realistic light, vertical composition, subject centered in the upper half of the frame."
SHOTS=json.loads(r'''__SHOTS__''')
N=__N__
for k,t in SHOTS.items():
    for s in range(N):
        im=pipe(prompt=t.replace("{G}",G)+" "+S,width=768,height=1344,num_inference_steps=4,guidance_scale=0.0,max_sequence_length=256,generator=torch.Generator("cpu").manual_seed(__SEED__+s)).images[0]
        im.save(f"/kaggle/working/{k}_{__SEED__+s}.jpg",quality=94); print(k,s,flush=True)
