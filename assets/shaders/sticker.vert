#version 330 core
layout(location = 0) in vec3 a_position;
layout(location = 1) in vec3 a_normal;
layout(location = 2) in mat4 a_model;
layout(location = 6) in vec3 a_color;
layout(location = 7) in float a_glow;

uniform mat4 u_view_proj;

out vec3 v_world;
out vec3 v_normal;
out vec3 v_color;
out float v_glow;

void main() {
    vec4 world = a_model * vec4(a_position, 1.0);
    v_world = world.xyz;
    v_normal = mat3(a_model) * a_normal;
    v_color = a_color;
    v_glow = a_glow;
    gl_Position = u_view_proj * world;
}
