    // Clip the view ray to a 270 m cloud layer and integrate front to back.
    if(abs(d.y)>.008){
        vec2 interval=(vec2(490.,760.)-skyEye.y)/d.y;
        float start=max(0.,min(interval.x,interval.y));
        float finish=min(8500.,max(interval.x,interval.y));
        float stride=(finish-start)/10.;
        if(stride>0.){
            vec3 sumCloud=vec3(0.);
            float transmission=1.;
            for(int j=0;j<10;j++){
                vec3 samplePos=skyEye.xyz+d*(start+(float(j)+.5)*stride);
                float layer=(samplePos.y-490.)/270.;
                vec2 st=cloudUV(samplePos,proj.z);
                float envelope=smoothstep(.0,.18,layer)*(1.-smoothstep(.48,1.,layer));
                float amount=.82*cloudBase(st)+.18*cloudNoise2(st*5.+layer*1.8);
                float density=smoothstep(.51-.34*cover,.77-.29*cover,amount)*envelope;
                if(density<.003) continue;
                float alpha=1.-exp(-density*stride*.021);
                float toward=cloudBase(cloudUV(samplePos+s*98.,proj.z));
                float light=exp(-3.2*max(0.,toward-.39+.2*cover)*(1.-layer));
                light+=.38*pow(max(mu,0.),12.)*light;
                vec3 skyLight=mix(vec3(.028,.04,.075),mix(vec3(.38,.47,.61),vec3(1.24,1.21,1.15),light),day);
                skyLight=mix(skyLight,burn,twi*(.18+.45*sunSide));
                sumCloud+=transmission*alpha*skyLight*(1.-.54*cover);
                transmission*=1.-alpha;
                if(transmission<.015) break;
            }
            col=mix(col,sumCloud+transmission*col,1.-smoothstep(5300.,8500.,start));
        }
    }
