#version 330 core
out float v_height;

void main() {
    vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
    v_height = p.y;
    gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}
