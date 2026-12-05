import bpy, sys, math, argparse
from mathutils import Vector
from pathlib import Path

def args_after_dash():
    raw = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    p=argparse.ArgumentParser()
    p.add_argument('--output',required=True); p.add_argument('--story-file',required=True)
    p.add_argument('--title',default='Roblox Story'); p.add_argument('--duration',type=int,default=15)
    p.add_argument('--width',type=int,default=720); p.add_argument('--height',type=int,default=1280)
    p.add_argument('--fps',type=int,default=24)
    return p.parse_args(raw)

def mat(name, color, metallic=0.0, rough=0.55, emission=0.0):
    m=bpy.data.materials.new(name); m.diffuse_color=(*color,1); m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(*color,1); bs.inputs['Metallic'].default_value=metallic
    bs.inputs['Roughness'].default_value=rough
    if emission:
        bs.inputs['Emission Color'].default_value=(*color,1); bs.inputs['Emission Strength'].default_value=emission
    return m

def cube(name, loc, scale, material, bevel=0.04):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o=bpy.context.object; o.name=name; o.dimensions=scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True); o.data.materials.append(material)
    if bevel:
        mod=o.modifiers.new('Rounded block edges','BEVEL'); mod.width=bevel; mod.segments=3
        o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
    return o

def key(obj, frame, prop='location'):
    obj.keyframe_insert(data_path=prop, frame=frame)

def aim(camera, target):
    camera.rotation_euler=(Vector(target)-camera.location).to_track_quat('-Z','Y').to_euler()

def make_avatar(name, x, shirt, skin, pants, scale=1.0):
    root=bpy.data.objects.new(name+' root',None); bpy.context.collection.objects.link(root); root.location=(x,0,0); root.empty_display_size=.25
    parts=[]
    def part(n,loc,size,material):
        o=cube(name+' '+n,loc,(size[0]*scale,size[1]*scale,size[2]*scale),material)
        o.parent=root; parts.append(o); return o
    torso=part('torso',(0,0,2.0),(0.9,.48,1.0),shirt)
    head=part('head',(0,0,2.72),(.68,.62,.68),skin)
    part('left eye',(-.15,-.315,2.79),(.07,.025,.08),mat(name+' eye black',(.008,.01,.02)))
    part('right eye',(.15,-.315,2.79),(.07,.025,.08),mat(name+' eye black2',(.008,.01,.02)))
    part('smile',(0,-.322,2.58),(.2,.025,.035),mat(name+' smile black',(.008,.01,.02)))
    arm_l=part('left arm',(-.59,0,2.0),(.28,.38,.86),skin)
    arm_r=part('right arm',(.59,0,2.0),(.28,.38,.86),skin)
    leg_l=part('left leg',(-.23,0,1.15),(.34,.42,.78),pants)
    leg_r=part('right leg',(.23,0,1.15),(.34,.42,.78),pants)
    return {'root':root,'torso':torso,'head':head,'arms':[arm_l,arm_r],'legs':[leg_l,leg_r],'parts':parts}

def animate_avatar(actor, start, end, hero=False):
    root=actor['root']; torso=actor['torso']; head=actor['head']
    root.location.x = root.location.x
    root.keyframe_insert(data_path='location',frame=start)
    for frame in range(start,end+1,max(1,(end-start)//8)):
        t=(frame-start)/max(1,end-start)
        torso.location.z=2.0 + .12*math.sin(t*math.tau*2)
        head.location.z=2.72 + .10*math.sin(t*math.tau*2)
        key(torso,frame); key(head,frame)
        for i,arm in enumerate(actor['arms']):
            arm.rotation_euler[1]=(-1 if i==0 else 1)*(.2 + .5*math.sin(t*math.tau*2))
            key(arm,frame,'rotation_euler')
        for i,leg in enumerate(actor['legs']):
            leg.rotation_euler[1]=(.28 if i==0 else -.28)*math.sin(t*math.tau*2)
            key(leg,frame,'rotation_euler')
    if hero:
        root.location.z=0; key(root,start)
        root.location.z=.55; key(root,int(start+(end-start)*.45))
        root.location.z=0; key(root,int(start+(end-start)*.7))

def main():
    a=args_after_dash(); story=Path(a.story_file).read_text(encoding='utf-8')
    bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
    scene=bpy.context.scene; scene.render.engine='CYCLES'; scene.cycles.device='CPU'
    scene.cycles.samples=8; scene.cycles.use_denoising=True
    scene.render.resolution_x=a.width; scene.render.resolution_y=a.height
    scene.render.resolution_percentage=100; scene.render.fps=a.fps; scene.frame_end=a.duration*a.fps
    scene.render.image_settings.file_format='FFMPEG'; scene.render.ffmpeg.format='MPEG4'
    scene.render.ffmpeg.codec='H264'; scene.render.ffmpeg.constant_rate_factor='MEDIUM'; scene.render.filepath=a.output
    scene.world.color=(.018,.025,.055)
    blue=mat('Hero electric blue',(.035,.22,.95),.12); skin=mat('Warm avatar skin',(.95,.62,.38))
    dark=mat('Midnight pants',(.035,.05,.11)); red=mat('Boss crimson',(.72,.035,.07),.08)
    boss_skin=mat('Boss face',(.95,.42,.22)); gold=mat('Legend gold',(1,.52,.06),.45)
    floor=mat('Arena floor',(.025,.045,.10),.25); neon=mat('Portal glow',(.02,.42,1),.1,.3,2.5)
    black=mat('Face details',(.006,.009,.02))
    cube('Arena platform',(0,0,-.28),(12,12,.55),floor,.22)
    # Ring markings and chunky arena pillars create a readable game-world set.
    for i in range(12):
        ang=i*math.tau/12
        p=cube('Arena gold marker',(4.4*math.cos(ang),4.4*math.sin(ang),.015),(.32,.32,.05),gold,.04)
    for x in (-4.6,4.6):
        for y in (-3.8,3.8):
            cube('Arena pillar',(x,y,1.35),(.55,.55,2.7),gold,.08)
            cube('Pillar light',(x,y,2.8),(.62,.62,.12),neon,.04)
    # A glowing portal in the background.
    bpy.ops.mesh.primitive_torus_add(major_radius=1.0,minor_radius=.10,major_segments=48,minor_segments=12,location=(0,2.5,2.0),rotation=(math.radians(90),0,0))
    portal=bpy.context.object; portal.name='Glowing spawn portal'; portal.data.materials.append(neon)
    hero=make_avatar('NOOB HERO',-.85,blue,skin,dark)
    boss=make_avatar('ARENA BOSS',3.2,red,boss_skin,black,1.45)
    boss['root'].rotation_euler[2]=math.radians(-12)
    # Oversized sword held near the hero, plus a sparkling impact burst.
    blade=cube('Legendary sword blade',(-1.35,-.35,1.9),(.12,.16,1.5),gold,.025)
    blade.rotation_euler[1]=math.radians(-24)
    cube('Sword handle',(-1.04,-.35,1.25),(.42,.2,.12),dark,.025)
    burst_mat=mat('Impact sparkle',(1,.72,.08),.1,.25,3)
    burst=cube('Victory impact burst',(0,-.5,2.3),(.12,.12,.12),burst_mat,.02)
    burst.scale=(.01,.01,.01); burst.keyframe_insert(data_path='scale',frame=1)
    burst.scale=(2.0,2.0,2.0); burst.keyframe_insert(data_path='scale',frame=int(scene.frame_end*.62))
    burst.scale=(.01,.01,.01); burst.keyframe_insert(data_path='scale',frame=int(scene.frame_end*.78))
    # Title card in the 3D world; spoken captions are burned in by the API layer.
    bpy.ops.object.text_add(location=(0,-.35,4.5),rotation=(math.radians(90),0,0))
    title=bpy.context.object; title.name='Story title'; title.data.body=a.title[:34]
    title.data.size=.34; title.data.align_x='CENTER'; title.data.materials.append(gold)
    # Multi-beat character blocking: entrance, dodge/jump, boss knockdown, victory.
    total=scene.frame_end; f1=1; f2=max(2,int(total*.28)); f3=max(f2+1,int(total*.58)); f4=max(f3+1,int(total*.82))
    animate_avatar(hero,f1,total,True); animate_avatar(boss,f2,total,False)
    boss['root'].location.x=3.2; key(boss['root'],f1)
    boss['root'].location.x=1.7; key(boss['root'],f2)
    boss['root'].location.x=1.15; key(boss['root'],f3)
    boss['root'].rotation_euler[1]=0; key(boss['root'],f3,'rotation_euler')
    boss['root'].rotation_euler[1]=math.radians(82); key(boss['root'],f4,'rotation_euler')
    boss['root'].location.z=-.65; key(boss['root'],f4)
    hero['root'].location.x=-.85; key(hero['root'],f1)
    hero['root'].location.x=-.2; key(hero['root'],f3)
    hero['root'].location.x=-.2; key(hero['root'],total)
    # Camera follows the action with three deliberate reframings.
    bpy.ops.object.camera_add(location=(5.6,-11.5,4.6)); cam=bpy.context.object
    cam.data.lens=48; scene.camera=cam
    for frame,loc,target,lens in [
        (f1,(5.6,-11.5,4.6),(0,0,2.0),48),
        (f2,(4.0,-10.2,3.8),(.3,0,2.0),52),
        (f3,(2.6,-8.8,3.3),(.4,0,2.0),58),
        (f4,(4.4,-10.5,4.0),(0,0,1.9),50),
        (total,(4.4,-10.5,4.0),(0,0,1.9),50)]:
        cam.location=loc; aim(cam,target); cam.data.lens=lens
        key(cam,frame); key(cam,frame,'rotation_euler'); key(cam.data,frame,'lens')
    for loc,power,size,color in [((4,-5,8),1500,5,(.48,.65,1)),((-4,-2,5),1000,4,(.18,.35,1)),((0,4,7),1300,3,(1,.42,.12))]:
        bpy.ops.object.light_add(type='AREA',location=loc); light=bpy.context.object
        light.data.energy=power; light.data.shape='DISK'; light.data.size=size; light.data.color=color
        light.rotation_euler=(Vector((0,0,2))-light.location).to_track_quat('-Z','Y').to_euler()
    scene.view_settings.view_transform='AgX'; scene.frame_set(1)
    bpy.ops.render.render(animation=True)

if __name__=='__main__': main()
