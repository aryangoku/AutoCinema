shader_type spatial;
render_mode specular_schlick_ggx;
varying vec3 world_pos;
void vertex(){
 world_pos=(MODEL_MATRIX*vec4(VERTEX,1.0)).xyz;
 VERTEX.y+=sin(world_pos.x*0.65+TIME*0.7)*0.04+cos(world_pos.z*0.45+TIME*0.45)*0.05;
}
void fragment(){
 float ripples=sin(world_pos.x*3.0+TIME)*sin(world_pos.z*1.5+TIME*0.6);
 ALBEDO=vec3(0.035,0.095,0.11)+ripples*0.008;
 ROUGHNESS=0.3; METALLIC=0.5;
 NORMAL_MAP=normalize(vec3(sin(world_pos.x*2.0+TIME)*0.15,cos(world_pos.z*1.3+TIME)*0.15,1.0))*0.5+0.5;
}
