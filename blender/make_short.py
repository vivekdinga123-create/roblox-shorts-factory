import bpy,sys,math,argparse
from mathutils import Vector
from pathlib import Path
def cli():
 r=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []; p=argparse.ArgumentParser()
 p.add_argument('--output',required=True);p.add_argument('--story-file',required=True);p.add_argument('--title',default='Roblox Story')
 p.add_argument('--duration',type=int,default=15);p.add_argument('--width',type=int,default=720);p.add_argument('--height',type=int,default=1280);p.add_argument('--fps',type=int,default=24)
 return p.parse_args(r)
def mat(n,c,metal=0,emit=0):
 m=bpy.data.materials.new(n);m.diffuse_color=(*c,1);m.use_nodes=True;b=m.node_tree.nodes.get('Principled BSDF');b.inputs['Base Color'].default_value=(*c,1);b.inputs['Metallic'].default_value=metal;b.inputs['Roughness'].default_value=.62
 if emit:b.inputs['Emission Color'].default_value=(*c,1);b.inputs['Emission Strength'].default_value=emit
 return m
def cube(n,l,s,m):
 bpy.ops.mesh.primitive_cube_add(size=1,location=l);o=bpy.context.object;o.name=n;o.dimensions=s;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(m)
 b=o.modifiers.new('Soft edges','BEVEL');b.width=.035;b.segments=2;o.modifiers.new('Weighted normals','WEIGHTED_NORMAL');return o
def label(t,l,z,m):
 bpy.ops.object.text_add(location=l,rotation=(math.radians(90),0,0));o=bpy.context.object;o.data.body=t;o.data.size=z;o.data.align_x='CENTER';o.data.materials.append(m)
def avatar(n,x,y,shirt,skin,pants,hair,expr='normal',scale=1):
 root=bpy.data.objects.new(n+' rig',None);bpy.context.collection.objects.link(root);root.location=(x,y,0)
 def part(k,l,s,m):
  o=cube(n+' '+k,l,tuple(v*scale for v in s),m);o.parent=root;return o
 part('torso',(0,0,1.95),(.86,.43,.95),shirt);part('head',(0,0,2.68),(.68,.62,.68),skin);part('hair',(0,.02,3.02),(.72,.66,.22),hair)
 eye=mat(n+' eyes',(.01,.012,.02));white=mat(n+' eye shine',(1,1,1))
 for ex in (-.15,.15):part('eye',(ex,-.319,2.73),(.075,.025,.09),eye);part('glint',(ex-.018,-.337,2.76),(.02,.012,.02),white)
 part('mouth',(0,-.333,2.54 if expr=='sad' else 2.55),(.18,.025,.045),eye)
 if expr=='angry':
  part('left brow',(-.15,-.33,2.87),(.18,.035,.045),hair);part('right brow',(.15,-.33,2.87),(.18,.035,.045),hair)
 arms=[part('arm L',(-.57,0,1.96),(.27,.38,.82),skin),part('arm R',(.57,0,1.96),(.27,.38,.82),skin)]
 legs=[part('leg L',(-.22,0,1.12),(.32,.4,.78),pants),part('leg R',(.22,0,1.12),(.32,.4,.78),pants)]
 return root,arms,legs
def animate(a,start,end,role=0):
 root,arms,legs=a
 # Continuous walk cycle with a readable reaction/gesture beat.
 for i in range(17):
  f=start+int((end-start)*i/16);t=i/16;phase=t*math.tau*2
  for j,o in enumerate(arms):
   swing=(1 if j else -1)*.58*math.sin(phase)
   if .48<t<.72: swing += (1 if j else -1)*(.85 if role==0 else -.35)
   o.rotation_euler[1]=swing;o.keyframe_insert(data_path='rotation_euler',frame=f)
  for j,o in enumerate(legs):
   o.rotation_euler[1]=(.28 if j==0 else -.28)*math.sin(phase)
   o.keyframe_insert(data_path='rotation_euler',frame=f)
  root.location.z=.045*abs(math.sin(phase))
  root.keyframe_insert(data_path='location',frame=f)
 if root.animation_data and root.animation_data.action:
  for fc in root.animation_data.action.fcurves:
   for kp in fc.keyframe_points: kp.interpolation='BEZIER'
def lighting(cx,warm=False):
 for loc,power,color in [((cx+4,-5,9),1400,(1,.72,.48) if warm else (.62,.75,1)),((cx-4,-1,6),900,(.32,.48,1)),((cx,4,8),1600,(1,.42,.18))]:
  bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.data.energy=power;o.data.shape='DISK';o.data.size=5;o.data.color=color;o.rotation_euler=(Vector((cx,0,2))-o.location).to_track_quat('-Z','Y').to_euler()
def make_sets(m):
 sets=[]
 # 1: warm family home
 x=-18;cube('Home floor',(x,0,-.2),(12,10,.4),m['wood']);cube('Home rear wall',(x,4.7,3),(12,.3,6),m['wall'])
 for xx in (-5.5,5.5):cube('Home side wall',(x+xx,1,3),(.3,8,6),m['wall'])
 cube('Dining table',(x,-.2,1.1),(3.4,1.5,.2),m['wood']);cube('Kitchen counter',(x+3,2,1.2),(2.4,.7,.3),m['dark'])
 label('HOME',(x,4.3,5.1),.45,m['gold'])
 a=avatar('Worried noob',x+.8,-1,m['gray'],m['skin'],m['pants'],m['hair'],'sad');b=avatar('Parent',x-2,.3,m['brown'],m['skin2'],m['darkpants'],m['hair2']);sets.append(([a,b],(x,-10,4),(x,0,1.9)));lighting(x,True)
 # 2: royal rank plaza and audience
 x=-6;cube('Castle plaza',(x,0,-.25),(14,14,.5),m['stone'])
 for side in (-1,1):
  cube('Castle tower',(x+side*5.5,2,3),(1.5,1.5,6),m['dark']);cube('Tower roof',(x+side*5.5,2,6.5),(2,2,1),m['red'])
 cube('Rank dais',(x,1,.35),(3.6,2.8,.7),m['dark']);cube('Magic rank crystal',(x,1,2.2),(.8,.8,2.8),m['glow']);label('RANK TRIAL',(x,1,4.1),.48,m['gold'])
 for row in range(3):
  for side in (-1,1):
   xx=x+side*(4.1+row*.55);cube('Crowd stand',(xx,3+row*.7,1+row*.58),(1,5,.5),m['dark'])
   for j in range(6):avatar('Spectator',xx,.7+j*.8,m['crowd'][j%5],m['skin'],m['darkpants'],m['hair2'],scale=.36)
 a=avatar('Rank challenger',x-.8,-1.5,m['blue'],m['skin'],m['pants'],m['hair']);b=avatar('Rank rival',x+2,.1,m['red'],m['skin2'],m['darkpants'],m['hair2'],'angry',1.25);sets.append(([a,b],(x+5,-11,5),(x,1,2)));lighting(x)
 # 3: forest journey
 x=6;cube('Forest path',(x,0,-.3),(10,16,.35),m['stone'])
 for side in (-1,1):
  for j in range(7):
   xx=x+side*3.6;yy=-5+j*1.8;cube('Tree trunk',(xx,yy,1.5),(.55,.55,3),m['wood'])
   bpy.ops.mesh.primitive_cone_add(vertices=7,radius1=1.5,depth=3,location=(xx,yy,3.8));bpy.context.object.data.materials.append(m['green'])
 for j in range(5):
  bpy.ops.mesh.primitive_cone_add(vertices=5,radius1=2.8,depth=5,location=(x-8+j*4,7,2.5));bpy.context.object.data.materials.append(m['mountain'])
 label('THE WILDS',(x,5,5.5),.42,m['gold']);a=avatar('Travelling hero',x,-1.5,m['blue'],m['skin'],m['pants'],m['hair'],'angry');b=avatar('Forest guide',x+1.8,1,m['green2'],m['skin2'],m['darkpants'],m['hair2']);sets.append(([a,b],(x+5,-10,4),(x,0,1.8)));lighting(x)
 # 4: dark final boss throne room
 x=18;cube('Throne hall floor',(x,0,-.25),(14,14,.5),m['dark'])
 for side in (-1,1):
  for yy in (-3,1,5):cube('Throne pillar',(x+side*5,yy,3),(.8,.8,6),m['steel'])
 cube('Throne',(x,3,1.6),(3,1.3,3.2),m['steel']);cube('Throne back',(x,3.5,3.6),(3.2,.45,2.2),m['steel']);label('FINAL BOSS',(x,2.65,5.2),.46,m['gold'])
 for j in range(8):cube('Blue flame',(x-4+j*1.15,5,.5),(.12,.12,1.1),m['glow'])
 a=avatar('Final hero',x-1.4,-2,m['blue'],m['skin'],m['pants'],m['hair'],'angry',1.05);b=avatar('Dark overlord',x+1.6,1,m['red'],m['skin2'],m['darkpants'],m['steel'],'angry',1.65);sets.append(([a,b],(x+5,-11,5),(x,0,2.4)));lighting(x)
 return sets
def main():
 a=cli();story=Path(a.story_file).read_text(encoding='utf-8')
 bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False);s=bpy.context.scene
 s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=8;s.cycles.use_denoising=True
 s.render.resolution_x=a.width;s.render.resolution_y=a.height;s.render.resolution_percentage=100;s.render.fps=a.fps;s.frame_end=a.duration*a.fps
 s.render.image_settings.file_format='FFMPEG';s.render.ffmpeg.format='MPEG4';s.render.ffmpeg.codec='H264';s.render.ffmpeg.constant_rate_factor='MEDIUM';s.render.filepath=a.output;s.world.color=(.025,.035,.065);s.view_settings.view_transform='AgX'
 m={'wood':mat('Oak',(.25,.105,.045)),'wall':mat('Plaster',(.62,.48,.32)),'dark':mat('Charcoal',(.025,.035,.06),.2),'gold':mat('Gold',(1,.55,.08),.45,1.2),'gray':mat('Grey shirt',(.48,.52,.58)),'brown':mat('Brown coat',(.24,.09,.045)),'skin':mat('Skin',(.92,.59,.39)),'skin2':mat('Pale skin',(.96,.72,.53)),'pants':mat('Navy pants',(.035,.055,.12)),'darkpants':mat('Dark pants',(.035,.04,.055)),'hair':mat('Brown hair',(.12,.055,.025)),'hair2':mat('Dark hair',(.035,.025,.02)),'blue':mat('Hero blue',(.035,.19,.8),.1),'red':mat('Crimson',(.55,.025,.045),.1),'stone':mat('Stone',(.19,.22,.28)),'glow':mat('Magic glow',(.12,.42,1),.1,3),'crowd':[mat('Crowd '+str(i),c) for i,c in enumerate([(.2,.35,.65),(.6,.12,.1),(.15,.45,.25),(.65,.4,.12),(.35,.25,.55)])],'green':mat('Leaves',(.045,.2,.09)),'green2':mat('Guide green',(.08,.35,.16)),'mountain':mat('Mountain',(.16,.2,.28)),'steel':mat('Steel',(.12,.17,.24),.65)}
 sets=make_sets(m);bpy.ops.object.camera_add(location=(0,-12,4));cam=bpy.context.object;cam.data.lens=48;s.camera=cam;total=s.frame_end
 for i,((actors,loc,target),lens) in enumerate(zip(sets,[48,52,44,58])):
  start=1+int(total*i/4);end=int(total*(i+1)/4);cam.location=loc;cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.lens=lens
  for f in (start,end):cam.keyframe_insert(data_path='location',frame=f);cam.keyframe_insert(data_path='rotation_euler',frame=f);cam.data.keyframe_insert(data_path='lens',frame=f)
  animate(actors[0],start,end,0);animate(actors[1],start,end,1)
 if cam.animation_data and cam.animation_data.action:
  for fc in cam.animation_data.action.fcurves:
   for kp in fc.keyframe_points: kp.interpolation='BEZIER'
 # Stronger contrast and cleaner high-quality encode.
 s.cycles.samples=24
 s.view_settings.view_transform='AgX'
 s.view_settings.look='AgX - Medium High Contrast'
 s.render.ffmpeg.constant_rate_factor='HIGH'
 s.frame_set(1);bpy.ops.render.render(animation=True)
if __name__=='__main__':main()
