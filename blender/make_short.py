import bpy, sys, math, argparse
from mathutils import Vector
from pathlib import Path

def args_after_dash():
    raw = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    p=argparse.ArgumentParser(); p.add_argument('--output',required=True); p.add_argument('--story-file',required=True); p.add_argument('--title',default='Roblox Story'); p.add_argument('--duration',type=int,default=15); p.add_argument('--width',type=int,default=720); p.add_argument('--height',type=int,default=1280); p.add_argument('--fps',type=int,default=24)
    return p.parse_args(raw)

def mat(name, color, metallic=0.0, rough=0.55):
    m=bpy.data.materials.new(name); m.diffuse_color=(*color,1); m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF'); bs.inputs['Base Color'].default_value=(*color,1); bs.inputs['Metallic'].default_value=metallic; bs.inputs['Roughness'].default_value=rough
    return m

def cube(name, loc, scale, material, bevel=0.04):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o=bpy.context.object; o.name=name; o.dimensions=scale; bpy.ops.object.transform_apply(location=False, rotation=False, scale=True); o.data.materials.append(material)
    if bevel:
        mod=o.modifiers.new('Soft block edges','BEVEL'); mod.width=bevel; mod.segments=2
        o.modifiers.new('Weighted corner normals','WEIGHTED_NORMAL')
    return o

def main():
    a=args_after_dash(); story=Path(a.story_file).read_text(encoding='utf-8')
    bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
    scene=bpy.context.scene
    # EEVEE requires a working EGL/GPU context, which is unavailable on many
    # headless Railway containers. Cycles CPU rendering avoids EGL entirely.
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.samples=8
    scene.cycles.use_denoising=True
    scene.render.resolution_x=a.width; scene.render.resolution_y=a.height; scene.render.resolution_percentage=100; scene.render.fps=a.fps; scene.frame_end=a.duration*a.fps
    scene.render.image_settings.file_format='FFMPEG'; scene.render.ffmpeg.format='MPEG4'; scene.render.ffmpeg.codec='H264'; scene.render.ffmpeg.constant_rate_factor='MEDIUM'; scene.render.filepath=a.output
    scene.world.color=(0.025,0.025,0.04)
    blue=mat('Hero blue',(0.045,0.25,0.95)); skin=mat('Warm skin',(0.95,0.62,0.38)); dark=mat('Dark pants',(0.045,0.06,0.12)); black=mat('Eyes',(0.008,0.01,0.02)); ground=mat('Stage',(0.025,0.045,0.09)); gold=mat('Accent',(1.0,0.55,0.08),0.3)
    cube('Stage',(0,0,-0.25),(9,9,0.5),ground,0.15)
    torso=cube('Avatar torso',(0,0,2.15),(1.05,0.58,1.15),blue,0.08)
    head=cube('Avatar head',(0,0,3.05),(0.78,0.72,0.78),skin,0.06)
    cube('Left eye',(-0.18,-0.37,3.13),(0.075,0.035,0.09),black,0.01); cube('Right eye',(0.18,-0.37,3.13),(0.075,0.035,0.09),black,0.01)
    cube('Smile',(0,-0.375,2.92),(0.22,0.035,0.035),black,0.01)
    limbs=[]
    for side,x in [('L',-0.68),('R',0.68)]:
        arm=cube(side+' arm',(x,0,2.2),(0.34,0.42,0.95),skin,0.05); limbs.append((arm,'arm',-1 if side=='L' else 1))
        leg=cube(side+' leg',(x*0.48,0,1.25),(0.42,0.48,0.95),dark,0.05); limbs.append((leg,'leg',-1 if side=='L' else 1))
    cube('Chest badge',(0,-0.305,2.35),(0.32,0.035,0.24),gold,0.025)
    bpy.ops.object.text_add(location=(0,-0.1,4.25), rotation=(math.radians(90),0,0)); txt=bpy.context.object; txt.data.body=a.title[:32]; txt.data.size=0.32; txt.data.align_x='CENTER'; txt.data.materials.append(gold)
    words=story.replace('\n',' ').split(); caption=' '.join(words[:12])
    bpy.ops.object.text_add(location=(0,-0.18,0.35), rotation=(math.radians(90),0,0)); cap=bpy.context.object; cap.data.body=caption[:72]; cap.data.size=0.16; cap.data.align_x='CENTER'; cap.data.materials.append(mat('Caption white',(0.95,0.97,1.0)))
    bpy.ops.object.camera_add(location=(5,-10,4.1)); cam=bpy.context.object; target=Vector((0,0,2.0)); cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler(); cam.data.lens=48; scene.camera=cam
    for loc,power,size,color in [((4,-5,7),1100,5,(0.55,0.7,1)),((-4,-2,4),850,4,(0.2,0.45,1)),((0,4,6),1200,3,(1,0.55,0.2))]:
        bpy.ops.object.light_add(type='AREA', location=loc); l=bpy.context.object; l.data.energy=power; l.data.shape='DISK'; l.data.size=size; l.data.color=color; l.rotation_euler=(Vector((0,0,2))-l.location).to_track_quat('-Z','Y').to_euler()
    for frame in range(1,scene.frame_end+1, max(1,a.fps//6)):
        t=frame/a.fps; phase=t*math.tau*2.0
        torso.location.z=2.15+0.07*math.sin(phase*2); torso.keyframe_insert(data_path='location',frame=frame)
        head.location.z=3.05+0.07*math.sin(phase*2); head.keyframe_insert(data_path='location',frame=frame)
        for obj,kind,side in limbs:
            if kind=='arm': obj.rotation_euler[1]=side*0.42*math.sin(phase); obj.keyframe_insert(data_path='rotation_euler',frame=frame)
            else: obj.location.z=1.25+0.16*math.sin(phase+ (0 if side<0 else math.pi)); obj.keyframe_insert(data_path='location',frame=frame)
    cam.keyframe_insert(data_path='location',frame=1); cam.location*=0.96; cam.keyframe_insert(data_path='location',frame=scene.frame_end)
    scene.view_settings.view_transform='AgX'; scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(a.output).with_suffix('.blend')))
    bpy.ops.render.render(animation=True)

if __name__=='__main__': main()
