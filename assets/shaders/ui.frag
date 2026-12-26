#version 330 core
in vec2 v_pos;
in vec2 v_uv;
flat in vec4 v_rect;
flat in vec4 v_color;
flat in vec4 v_clip;
flat in vec2 v_shape;

uniform sampler2D u_atlas;

out vec4 frag;

void main() {
    if (any(lessThan(v_pos, v_clip.xy)) || any(greaterThan(v_pos, v_clip.zw))) discard;
    float alpha;
    if (v_shape.y > 0.5) {
        alpha = texelFetch(u_atlas, ivec2(v_uv), 0).r;
    } else {
        vec2 half_size = v_rect.zw * 0.5;
        float radius = min(v_shape.x, min(half_size.x, half_size.y));
        vec2 q = abs(v_pos - v_rect.xy - half_size) - half_size + radius;
        float distance = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - radius;
        alpha = clamp(0.5 - distance, 0.0, 1.0);
    }
    frag = vec4(v_color.rgb, v_color.a * alpha);
}
