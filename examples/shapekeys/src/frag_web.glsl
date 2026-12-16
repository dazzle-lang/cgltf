#version 100

// frag.glsl for the web, in GLSL ES 1.00: floats need a precision, `in` is `varying`, and the
// colour is written to gl_FragColor.

precision mediump float;

varying vec3 fragPosition;
varying vec3 fragNormal;

uniform vec4 colDiffuse;
uniform vec3 lightDirection;
uniform vec3 viewPosition;

void main()
{
    vec3 normal = normalize(fragNormal);
    vec3 light = normalize(-lightDirection);

    float diffuse = max(dot(normal, light), 0.0);
    float ambient = 0.25;

    vec3 viewDir = normalize(viewPosition - fragPosition);
    vec3 halfwayDir = normalize(light + viewDir);

    float specular = pow(
        max(dot(normal, halfwayDir), 0.0),
        32.0
    ) * 0.2;

    vec3 lighting = vec3(ambient + diffuse * 0.75 + specular);

    gl_FragColor = vec4(colDiffuse.rgb * lighting, colDiffuse.a);
}
