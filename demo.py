"""Print research-only kinematic measurements; no engineering certification."""
import json
from pathlib import Path
from collapsecad.parameters import load_profile
from collapsecad.kinematics import evaluate_state
profile=load_profile(Path(__file__).with_name('data')/'development_profile.json')
rows=[]
for name,variant in profile.variants.items():
    for progress in [0,.25,.5,.75,1]:
        state=evaluate_state(variant,profile.mechanism,progress)
        bounds=[]
        for c in state.components:
            box=c.box.aabb()
            bounds.append({'name':c.name,'min_mm':[box.minimum.x,box.minimum.y,box.minimum.z],
                           'max_mm':[box.maximum.x,box.maximum.y,box.maximum.z]})
        rows.append({'variant':name,'progress':progress,'roof_top_mm':state.roof_top_z_mm,'components':bounds})
print(json.dumps({'certified':False,'scope':'simplified research box kinematics','states':rows},indent=2))
