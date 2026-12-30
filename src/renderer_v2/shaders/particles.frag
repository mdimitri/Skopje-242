#version 330
// One batch for translucent gases, spray and combustion. Each quad occupies
// one unit of a two-unit UV cell. Cell x selects the material, y its noise seed.
in vec2 fragTexCoord;
in vec4 fragColor;
uniform sampler2D texture0;
uniform vec2 lighting; // night fraction, overhead viewing angle squared
out vec4 finalColor;

vec3 fire(float heat) {
    vec3 coal = mix(vec3(.16,.055,.022), vec3(.96,.205,.018), smoothstep(.02,.4,heat));
    vec3 hot = mix(vec3(1.,.51,.045), vec3(1.,.97,.76), smoothstep(.6,1.,heat));
    return mix(coal, hot, smoothstep(.3,.63,heat));
}

void main() {
    vec2 cell = floor(fragTexCoord * .5);
    vec2 p = (fragTexCoord - cell * 2.) * 2. - 1.;
    float t = fragColor.a;
    float dark = lighting.x;
    if (cell.x == 5.) {
        float u = fragTexCoord.y;
        vec3 flow = texture(texture0,vec2(p.x*.31,u-fragColor.r)).rgb - .5;
        float r = abs(p.x + u * flow.x * .58);
        float core = 1. - smoothstep(.08,.72-.42*u,r);
        float mist = (1.-smoothstep(.24,1.,abs(p.x))) * u * (.46 + flow.z);
        vec3 water = vec3(.79,.88,.98) * (1.-.53*dark) * (1.+flow.y*.72);
        finalColor = vec4(water, clamp(core*(.86-.48*u) + mist,0.,.95));
        return;
    }
    float rim = 1. - smoothstep(.68,1.,dot(p,p));
    vec2 seed = cell.y * vec2(.373,.618);
    bool flame = cell.x == 3.;
    vec2 uv = seed + p * (flame ? vec2(.32,.14) : vec2(.19)) + vec2(0., t * (flame ? .39 : .12));
    vec3 curl = texture(texture0,uv).rgb - .5;
    vec2 q = p + curl.xy * .53;
    vec3 n = texture(texture0,seed.yx + q * .31 + vec2(.08,-.13)*t).rgb - .5;
    float field = 1. - length(q) + n.z * .82;
    float fade = 1. - smoothstep(.38,1.,t);
    vec3 col = fragColor.rgb;
    float a;
    if (flame) {
        // Narrow, wind-torn tip above a dense fuel-rich base.
        float width = .44 + .24*q.y;
        float fuel = width - abs(q.x + n.x*.28) - .36*q.y*q.y + n.z*.64;
        float heat = .44 + 1.16*fuel + .24*q.y - .63*t;
        col = fire(heat);
        a = smoothstep(-.17,.085,fuel) * smoothstep(.02,.34,heat) * fade;
    } else if (cell.x == 4.) {
        // Expansion initially exposes the luminous core. The outer folds
        // cool first and roll into the same smoke that outlives the flash.
        float heat = field * .62 + .64 - 1.65*t + n.x*.52 + curl.z*.42;
        vec3 soot = vec3(.16,.14,.13) * (.93 + n.y - .36*p.y);
        col = mix(soot, fire(heat), smoothstep(-.09,.22,heat));
        a = smoothstep(.01,.37,field) * fade;
    } else {
        float density = smoothstep(-.12,.75,field);
        float shade = .98 - .22*p.y + n.y*.49 + curl.z*.35;
        if (cell.x == 0.) { // smoke, with reflected firelight on the youngest soot
            float soot = 1. - smoothstep(.19,.46,col.r);
            col = (col + t*.22) * shade * (1. - .58*dark);
            col += vec3(.42,.135,.024) * soot * (1.-smoothstep(.0,.32,t)) * max(0.,p.y+.36);
            a = density * (.46 + .43*soot) * smoothstep(0.,.11,t) * fade;
            // Looking along the plume stacks every layer over the ignition point.
            a *= 1. - .84 * lighting.y;
        } else if (cell.x == 1.) { // exhaust
            a = density * (.095 + .34*(1.-col.r)) * smoothstep(0.,.09,t) * (1.-t);
            col *= shade * (1. - .58*dark);
        } else if (cell.x == 6.) { // dust off the ground, seen from a hand's breadth away
            a = density * .44 * smoothstep(0.,.05,t) * (1.-t) * (1.-t);
            finalColor = vec4(col * shade * (1. - .62*dark), rim * a * (1. - smoothstep(4.,14.,gl_FragCoord.w)));
            return;
        } else { // fine spray and low dust
            a = density * (.31 + .55*n.y) * (1.-t);
        }
    }
    // Soften the transition as the chase camera passes through a plume.
    finalColor = vec4(col, rim * a * (1. - smoothstep(.55,1.9,gl_FragCoord.w)));
}
