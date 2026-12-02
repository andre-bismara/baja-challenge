"""Simple, portable lighting shader (GLSL 1.30, same as Ursina's default).

Computes each face normal on the fly (dFdx/dFdy), so it works with
any mesh, even without normals, giving a shaded "low poly" look.
It also applies distance fog.
"""

from ursina import Vec3, Vec2, color
from ursina.shader import Shader

iluminado = Shader(name="iluminado", language=Shader.GLSL, vertex="""
#version 130
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelMatrix;
in vec4 p3d_Vertex;
in vec2 p3d_MultiTexCoord0;
in vec4 p3d_Color;
uniform vec2 texture_scale;
uniform vec2 texture_offset;
out vec2 uvs;
out vec4 vertex_color;
out vec3 vertex_world_position;

void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    uvs = (p3d_MultiTexCoord0 * texture_scale) + texture_offset;
    vertex_color = p3d_Color;
    vertex_world_position = (p3d_ModelMatrix * p3d_Vertex).xyz;
}
""", fragment="""
#version 130
uniform sampler2D p3d_Texture0;
uniform vec4 p3d_ColorScale;
uniform vec3 camera_world_position;
uniform vec3 sol;
uniform vec4 neblina_cor;
uniform float neblina_inicio;
uniform float neblina_fim;
uniform float brilho;
uniform float relampago;
in vec2 uvs;
in vec4 vertex_color;
in vec3 vertex_world_position;
out vec4 cor;

void main() {
    vec3 n = normalize(cross(dFdx(vertex_world_position), dFdy(vertex_world_position)));
    vec3 v = camera_world_position - vertex_world_position;
    if (dot(n, v) < 0.0) n = -n;
    float difusa = max(dot(n, normalize(sol)), 0.0);
    float ceu = 0.5 + 0.5 * n.y;
    float luz = 0.42 + 0.45 * difusa + 0.18 * ceu;
    cor = texture(p3d_Texture0, uvs) * p3d_ColorScale * vertex_color;
    cor.rgb *= luz * brilho;
    float t = clamp((length(v) - neblina_inicio) / (neblina_fim - neblina_inicio), 0.0, 1.0);
    cor.rgb = mix(cor.rgb, neblina_cor.rgb, t * neblina_cor.a);
    cor.rgb = mix(cor.rgb, vec3(0.80, 0.84, 1.0), relampago * 0.6);
}
""", default_input={
    "texture_scale": Vec2(1, 1),
    "texture_offset": Vec2(0, 0),
    "brilho": 1.0,
    "sol": Vec3(0.45, 0.8, -0.35),
    "neblina_cor": color.rgba32(200, 200, 210, 0),
    "neblina_inicio": 150.0,
    "neblina_fim": 900.0,
    "camera_world_position": Vec3(0, 0, 0),
})


def _pos_camera():
    from ursina import camera
    return camera.world_position


iluminado.continuous_input["camera_world_position"] = _pos_camera


def definir_neblina(cor, inicio=150.0, fim=900.0, brilho=1.0):
    """Fog colour/range and the overall light level (1.5.0: night tracks use brilho < 1)."""
    for sh in (iluminado, iluminado_suave):
        sh.default_input["brilho"] = brilho
    for sh in (iluminado, iluminado_suave, ceu_neblina):
        sh.default_input["neblina_cor"] = cor
        sh.default_input["neblina_inicio"] = inicio
        sh.default_input["neblina_fim"] = fim


# Car paint: uses the mesh normals (smoothed in carro._malha), adds a sky reflection and a
# soft highlight. Same fog as the track shader.
iluminado_suave = Shader(name="iluminado_suave", language=Shader.GLSL, vertex="""
#version 130
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelMatrix;
in vec4 p3d_Vertex;
in vec3 p3d_Normal;
in vec2 p3d_MultiTexCoord0;
in vec4 p3d_Color;
uniform vec2 texture_scale;
uniform vec2 texture_offset;
out vec2 uvs;
out vec4 vertex_color;
out vec3 vertex_world_position;
out vec3 normal_world;

void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    uvs = (p3d_MultiTexCoord0 * texture_scale) + texture_offset;
    vertex_color = p3d_Color;
    vertex_world_position = (p3d_ModelMatrix * p3d_Vertex).xyz;
    normal_world = mat3(p3d_ModelMatrix) * p3d_Normal;
}
""", fragment="""
#version 130
uniform sampler2D p3d_Texture0;
uniform vec4 p3d_ColorScale;
uniform vec3 camera_world_position;
uniform vec3 sol;
uniform vec4 neblina_cor;
uniform float neblina_inicio;
uniform float neblina_fim;
uniform float brilho;
uniform float relampago;
in vec2 uvs;
in vec4 vertex_color;
in vec3 vertex_world_position;
in vec3 normal_world;
out vec4 cor;

void main() {
    vec3 v = camera_world_position - vertex_world_position;
    vec3 vd = normalize(v);
    vec3 n = normalize(normal_world);
    if (dot(n, vd) < 0.0) n = -n;
    vec3 l = normalize(sol);
    float difusa = max(dot(n, l), 0.0);
    float ceu = 0.5 + 0.5 * n.y;
    float luz = 0.40 + 0.50 * difusa + 0.20 * ceu;
    cor = texture(p3d_Texture0, uvs) * p3d_ColorScale * vertex_color;
    cor.rgb *= luz * brilho;
    // glossy highlight and a faint sky reflection at grazing angles
    float espec = pow(max(dot(n, normalize(l + vd)), 0.0), 40.0);
    float borda = pow(1.0 - max(dot(n, vd), 0.0), 3.0);
    cor.rgb += vec3(0.55, 0.55, 0.5) * espec * 0.5 + vec3(0.55, 0.68, 0.85) * borda * 0.22;
    float t = clamp((length(v) - neblina_inicio) / (neblina_fim - neblina_inicio), 0.0, 1.0);
    cor.rgb = mix(cor.rgb, neblina_cor.rgb, t * neblina_cor.a);
    cor.rgb = mix(cor.rgb, vec3(0.80, 0.84, 1.0), relampago * 0.6);
}
""", default_input={
    "texture_scale": Vec2(1, 1),
    "texture_offset": Vec2(0, 0),
    "brilho": 1.0,
    "sol": Vec3(0.45, 0.8, -0.35),
    "neblina_cor": color.rgba32(200, 200, 210, 0),
    "neblina_inicio": 150.0,
    "neblina_fim": 900.0,
    "camera_world_position": Vec3(0, 0, 0),
})
iluminado_suave.continuous_input["camera_world_position"] = _pos_camera


# Sky dome (1.4.1): the far ground is tinted with the fog colour, so the sky fades into that same
# colour at the horizon; otherwise the two meet in a thin line that flickers.
ceu_neblina = Shader(name="ceu_neblina", language=Shader.GLSL, vertex="""
#version 130
uniform mat4 p3d_ModelViewProjectionMatrix;
in vec4 p3d_Vertex;
in vec2 p3d_MultiTexCoord0;
in vec4 p3d_Color;
uniform vec2 texture_scale;
uniform vec2 texture_offset;
out vec2 uvs;
out vec4 vertex_color;
out vec3 direcao;

void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    uvs = (p3d_MultiTexCoord0 * texture_scale) + texture_offset;
    vertex_color = p3d_Color;
    direcao = p3d_Vertex.xyz;
}
""", fragment="""
#version 130
uniform sampler2D p3d_Texture0;
uniform vec4 p3d_ColorScale;
uniform vec4 neblina_cor;
uniform float relampago;
in vec2 uvs;
in vec4 vertex_color;
in vec3 direcao;
out vec4 cor;

void main() {
    cor = texture(p3d_Texture0, uvs) * p3d_ColorScale * vertex_color;
    float y = normalize(direcao).y;
    cor.rgb = mix(cor.rgb, neblina_cor.rgb, (1.0 - smoothstep(-0.02, 0.10, y)) * neblina_cor.a);
    cor.rgb = mix(cor.rgb, vec3(0.80, 0.84, 1.0), relampago * 0.6);
}
""", default_input={
    "texture_scale": Vec2(1, 1),
    "texture_offset": Vec2(0, 0),
    "neblina_cor": color.rgba32(200, 200, 210, 0),
})
