#if LAB_TRIO
using System;
using System.IO;
using System.Globalization;
using System.Security.Cryptography;
using System.Text.RegularExpressions;

internal static partial class Test {
    static bool swap;
    static readonly string[] CompilerVersions=new string[BankCount];

    // CompileBanks starts over from bank 0 on fallback. Reject a mixed
    // compiler/profile pair or identical payloads before arming the journal.
    static bool ComparableOutputs() {
        if(CompilerVersions[0]!=CompilerVersions[1] || Profiles[0]!=Profiles[1]) return false;
        foreach(string ext in new[]{".sodb",".psdb"}) {
            string left=Local("b0/128"+ext), right=Local("b1/128"+ext);
            Regular(left); Regular(right);
            if(new FileInfo(left).Length==0 || new FileInfo(right).Length==0 || Hash(left)==Hash(right))
                return false;
        }
        Note("K5 OUTPUTS same_compiler_abi_profile=1 distinct_sodb=1 distinct_psdb=1");
        return true;
    }

    static int SelectTrioBank() {
        // Only hosted WARP tests may force a choice. No choice is passed
        // to the measurement process via arguments, cwd or environment.
        if(ci) return swap?1:0;
        byte[] bytes=new byte[1];
        using(RandomNumberGenerator rng=RandomNumberGenerator.Create()) rng.GetBytes(bytes);
        return bytes[0]&1;
    }

    static void ReportTrio(string text,int selected) {
        long[] a=Snapshot(text,"before"), b=Snapshot(text,"after"), c=Snapshot(text,"delayed");
        for(int k=0;k<5;k++) Check(b[k]==c[k],"Son sayaçlar değişti.");
        Check(a[0]==b[0] && b[1]-a[1]==384,"Kayıt durumu veya çağrı sayısı tutarsız.");
        var outcome=Regex.Matches(text,@"(?m)^KIT TRIPLES calls=384 groups=32 stable=1 conflicts=(\d+)$");
        var rows=Regex.Matches(text,
            @"(?m)^KIT TRIO seq=(\d+) group=(\d+) slot=([0-3]) bank=([0-2]) us=(\d+\.\d{3})"+
            @" registered=([01]) made=1 miss=([01]) total=([01]) unknown=([01]) valid=([01])$");
        Check(rows.Count==384 && outcome.Count==1 && Regex.Matches(text,@"(?m)^KIT TRIO ").Count==384 &&
              Regex.Matches(text,@"(?m)^KIT TRIPLES ").Count==1,"Üçlü ölçüm eksik veya tutarsız.");
        bool[] seen=new bool[32];
        bool[,,] starts=new bool[4,4,2];
        decimal[][] times={new decimal[32],new decimal[32],new decimal[32]};
        int[] spikes=new int[3];
        int conflicts=0, group=-1, direction=0, misses=0, total=0, unknown=0;
        for(int i=0;i<rows.Count;i++) {
            var p=rows[i].Groups;
            int g=Int32.Parse(p[2].Value), s=Int32.Parse(p[3].Value), id=Int32.Parse(p[4].Value);
            Check(Int32.Parse(p[1].Value)==i && g<32 && s==(i%12)/3 && Int32.Parse(p[6].Value)==a[0],
                  "Ölçüm sırası veya kayıt durumu tutarsız.");
            // Per block and root, require exactly two opposite orders.
            // Each order covers all three banks once in each of four slots.
            int block=i/96, root=g%4, middle=(block+root+s)%3;
            if(i%12==0) {
                group=g;
                direction=(id+3-middle)%3;
                Check(!seen[g] && direction!=0 && !starts[block,root,direction-1],"Dengesiz grup sırası.");
                starts[block,root,direction-1]=true;
                seen[g]=true;
            }
            int offset=(s%2==0)?direction:3-direction;
            Check(g==group && id==(middle+3+(1-i%3)*offset)%3,"Üçlü çağrı sırası tutarsız.");
            if(s==0) {
                times[id][g]=Decimal.Parse(p[5].Value,CultureInfo.InvariantCulture);
                if(times[id][g]>=4000m) spikes[id]++;
            }
            int m=Int32.Parse(p[7].Value), t=Int32.Parse(p[8].Value), u=Int32.Parse(p[9].Value);
            bool valid=m+u<=1 && t<=m && (a[0]!=0 || m+u==1);
            Check(valid==(p[10].Value=="1"),"Sayaç tutarlılık işareti uyuşmadı.");
            if(!valid) conflicts++;
            misses+=m; total+=t; unknown+=u;
        }
        Check(misses==b[2]-a[2] && total==b[3]-a[3] && unknown==b[4]-a[4] &&
              conflicts==Int32.Parse(outcome[0].Groups[1].Value),"Sayaç farklarının toplamı uyuşmadı.");
        if(ci) Check(a[0]==0 && unknown==384 && conflicts==0,"WARP kontrolü beklenen sonucu vermedi.");
        string state=ci?"WARP_ONLY":a[0]==0?"NOT_OBSERVED":
                     conflicts!=0?"COUNTER_CONFLICT":unknown!=0?"UNKNOWN":"OBSERVED";
        Note("K5 SUMMARY groups=32 calls=384 registered="+a[0]+" conflicts="+conflicts+" state="+state);
        for(int id=0;id<3;id++) {
            Array.Sort(times[id]);
            decimal median=(times[id][15]+times[id][16])/2m;
            Note("K5 FIRST bank="+id+" n=32 median_us="+median.ToString("F4")+" ge4000="+spikes[id]);
            string label=id==selected?"Derlendi ve kaydedildi":id==2?"Önceden derlenmedi":"Yalnızca derlendi";
            Say(label+" | İlk çağrı medyanı "+median.ToString("F2").Replace('.',',')+
                " µs | En az 4 ms süren "+spikes[id]+"/32");
        }
        Say(a[0]==0?"Varsayılan önbellek dosyası görünmedi.":"Varsayılan önbellek dosyası görüldü.");
        if(conflicts!=0) Say("Sayaçlar "+conflicts+" çağrıda tutarsız.");
        Say("İsabet oranı hesaplanmadı. Oyun içi takılma ve FPS ölçülmedi.");
    }
}
#endif
