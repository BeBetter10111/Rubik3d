#version 330 core
layout(location = 0) in vec4 a_rect;   // x, y, width, height in window units
layout(location = 1) in vec4 a_uv;     // same, in atlas texels
layout(location = 2) in vec4 a_color;
layout(location = 3) in vec4 a_clip;   // x0, y0, x1, y1
layout(location = 4) in vec2 a_shape;  // corner radius, 1 = textured

uniform vec2 u_window;

out vec2 v_pos;
out vec2 v_uv;
flat out vec4 v_rect;
flat out vec4 v_color;
flat out vec4 v_clip;
flat out vec2 v_shape;

void main() {
    vec2 corner = vec2(gl_VertexID & 1, gl_VertexID >> 1);
    v_pos = a_rect.xy + corner * a_rect.zw;
    v_uv = a_uv.xy + corner * a_uv.zw;
    v_rect = a_rect;
    v_color = a_color;
    v_clip = a_clip;
    v_shape = a_shape;
    vec2 ndc = v_pos / u_window * 2.0 - 1.0;
    gl_Position = vec4(ndc.x, -ndc.y, 0.0, 1.0);
}
