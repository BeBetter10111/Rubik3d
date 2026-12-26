#version 330 core
in float v_height;
out vec4 frag;

void main() {
    vec3 color = mix(vec3(0.055, 0.065, 0.085), vec3(0.135, 0.155, 0.195), v_height);
    // Dither: a dark 8-bit gradient shows bands otherwise.
    float noise = fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453);
    frag = vec4(color + (noise - 0.5) / 255.0, 1.0);
}
