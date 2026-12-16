#version 100

// vert.glsl for the web: raylib draws there with OpenGL ES 2 (WebGL), whose GLSL is ES 1.00,
// so `in` and `out` are `attribute` and `varying`.

attribute vec3 vertexPosition;
attribute vec3 vertexNormal;

uniform mat4 mvp;
uniform mat4 matModel;
uniform mat4 matNormal;

varying vec3 fragPosition;
varying vec3 fragNormal;

void main()
{
    vec4 worldPosition = matModel * vec4(vertexPosition, 1.0);

    fragPosition = worldPosition.xyz;
    fragNormal = normalize(
        (matNormal * vec4(vertexNormal, 0.0)).xyz
    );

    gl_Position = mvp * vec4(vertexPosition, 1.0);
}
