# Usage: push.py stills|i2v [N SEED] -> build/<name>/ ready for `kaggle kernels push`
import json,sys,os
D=os.path.dirname(os.path.abspath(__file__)); n=sys.argv[1]; o=f"{D}/build/{n}"; os.makedirs(o,exist_ok=True)
s=open(f"{D}/{n}/{n}.py").read()
if n=="stills":
    s=s.replace("__SHOTS__",open(f"{D}/shots.json").read()).replace("__N__",sys.argv[2]).replace("__SEED__",sys.argv[3])
s=s.replace("__MOTION__",open(f"{D}/motion.json").read())
open(f"{o}/{n}.py","w").write(s)
json.dump({"id":f"hananosizuka/gorita-{n}","title":f"gorita-{n}","code_file":f"{n}.py","language":"python","kernel_type":"script","is_private":True,"enable_gpu":True,"enable_internet":True,"dataset_sources":[],"kernel_sources":["hananosizuka/gorita-stills"] if n=="i2v" else [],"competition_sources":[],"model_sources":[]},open(f"{o}/kernel-metadata.json","w"))
