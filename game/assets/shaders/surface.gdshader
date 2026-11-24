shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;
uniform vec4 base_color : source_color = vec4(0.4, 0.3, 0.2, 1.0);
uniform int surface_kind = 0;
varying vec3 world_pos;
varying vec3 world_normal;
float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1,311.7))) * 43758.5453); }
float noise(vec2 p) {
 vec2 i=floor(p), f=fract(p); f=f*f*(3.0-2.0*f);
 return mix(mix(hash(i), hash(i+vec2(1,0)), f.x), mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);
}
void vertex() { world_pos=(MODEL_MATRIX*vec4(VERTEX,1.0)).xyz; world_normal=MODEL_NORMAL_MATRIX*NORMAL; }
void fragment() {
 vec3 n=abs(normalize(world_normal));
 vec2 q=n.y>0.6 ? world_pos.xz : (n.z>0.6 ? world_pos.xy : world_pos.zy);
 float detail=noise(q*95.0)*0.12+noise(q*7.0)*0.12;
 float shade=0.85+detail;
 ROUGHNESS=0.86;
 if(surface_kind==0) {
  vec2 board=vec2(q.x/0.24, (q.y+floor(q.x/0.24)*0.73)/2.6);
  vec2 seam=smoothstep(vec2(0.012),vec2(0.04),fract(board))*smoothstep(vec2(0.012),vec2(0.04),1.0-fract(board));
  float grain=sin(q.y*9.0+noise(q*vec2(1.8,0.2))*25.0+sin(q.x*70.0))*0.08;
  shade=(0.69+hash(floor(board))*0.35+detail+grain)*mix(0.48,1.0,seam.x*seam.y);
  ROUGHNESS=0.72;
 } else if(surface_kind==1) {
  vec2 cell=vec2(q.x*1.6+mod(floor(q.y*3.2),2.0)*0.5,q.y*3.2);
  vec2 edge=min(fract(cell),1.0-fract(cell));
  shade=(0.72+hash(floor(cell))*0.38+detail)*mix(0.45,1.0,smoothstep(0.018,0.05,min(edge.x,edge.y)));
 } else if(surface_kind==2) {
  shade=0.8+noise(q*3.0)*0.28+detail;
 } else if(surface_kind==3) {
  METALLIC=0.75; ROUGHNESS=0.43+noise(q*30.0)*0.2; shade=0.7+detail+noise(q*2.0)*0.2;
 } else if(surface_kind==4) {
  shade=0.9+noise(q*50.0)*0.12; ROUGHNESS=1.0;
 } else if(surface_kind==5) {
  shade=0.85+detail+sin(q.x*140.0)*sin(q.y*140.0)*0.025; ROUGHNESS=1.0;
 }
 ALBEDO=base_color.rgb*shade;
}
