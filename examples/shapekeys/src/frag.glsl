#version 330

// A light from one direction, an ambient quarter, and a soft highlight towards the camera, on
// the material's colour. frag_web.glsl is the same shader for a browser, in GLSL ES 1.00.

in vec3 fragPosition;
in vec3 fragNormal;

uniform vec4 colDiffuse;
uniform vec3 lightDirection;
uniform vec3 viewPosition;

out vec4 finalColor;

void main()
{
    vec3 normal = normalize(fragNormal);
    vec3 light = normalize(-lightDirection);

    float diffuse = max(dot(normal, light), 0.0);
    float ambient = 0.25;

    vec3 viewDir = normalize(viewPosition - fragPosition);
    vec3 halfwayDir = normalize(light + viewDir);
    float specular = pow(max(dot(normal, halfwayDir), 0.0), 32.0) * 0.2;

    vec3 lighting = vec3(ambient + diffuse * 0.75 + specular);
    finalColor = vec4(colDiffuse.rgb * lighting, colDiffuse.a);
}
