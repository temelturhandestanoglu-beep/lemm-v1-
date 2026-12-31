            V pool[24];
            for(int k=0;k<16;k++)pool[k]=taps[k];
            constexpr int extra[8][2]={{-24,7},{24,-7},{8,24},{-8,-24},{-23,-17},{23,17},{21,-21},{-21,21}};
            for(int k=0;k<8;k++)pool[16+k]=tap(extra[k][0],extra[k][1]);
            float angle=0;
            std::fill(f+12,f+21,0.f);
            for(int k=0;k<24;k++){
                auto a=pool[k],b=pool[(k+5)%24];
                float L=lum(a),ma=0,mb=0,cross=0;
                for(int t=0;t<3;t++){
                    int u=(t+1)%3;
                    float q=(a[t]-L)/(.06f+L);
                    f[t+12]+=clamp(q,-.75f,.75f)/8;
                    f[t+15]+=min(abs(q),.75f)/8;
                    f[t+18]+=sat((.15f-a[t])*8)/12;
                    ma=max(ma,abs(a[t]-x[t]));
                    mb=max(mb,abs(b[t]-x[t]));
                    cross=max(cross,abs((a[t]-x[t])*(b[u]-x[u])-(a[u]-x[u])*(b[t]-x[t])));
                }
                angle=max(angle,cross/(.05f+(ma+mb)));
            }
            g=sat((angle-.011f)*100);
            dark*=sat((lum(tap(30,0))-v)*7-1);
