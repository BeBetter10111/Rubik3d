#version 330 core
in vec3 v_world;
in vec3 v_normal;
in vec3 v_color;
in float v_glow;

uniform vec3 u_eye;
uniform vec3 u_light;

out vec4 frag;

void main() {
    vec3 n = normalize(v_normal);
    vec3 to_eye = normalize(u_eye - v_world);
    vec3 to_light = normalize(u_light - v_world);
    float diffuse = max(dot(n, to_light), 0.0);
    float specular = pow(max(dot(n, normalize(to_light + to_eye)), 0.0), 60.0);
    // High ambient keeps every visible face readable, so red never drifts into orange.
    vec3 color = v_color * (0.80 + 0.26 * diffuse) + vec3(0.10) * specular;
    color = mix(color, min(color * 1.25 + 0.10, vec3(1.0)), v_glow);
    frag = vec4(color, 1.0);
}
