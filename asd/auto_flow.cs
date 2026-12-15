// Kits 3–5. Only this program schedules temporary synthetic registrations.
// Never infer consumption from successful registration or timings alone.
using System;
using System.IO;
using System.Text;
using System.Globalization;
using System.Text.RegularExpressions;
using System.Threading;
using System.Net;

internal static partial class Test {
#if !LAB_PAIR
    static int observed, flagged, consistent, unexpected, contrasts, coldMissSignals, uncertainControls;
#endif
    static bool simulated;
    static void VerifyTools() {
        foreach(string p in new[]{"","manager.exe","D3D12",@"D3D12\D3D12Core.dll"}) Regular(Local(p));
        int slot=Array.IndexOf(KitManifest.Files,"manager.exe");
        Check(slot>=0 && Hash(Local("manager.exe"))==KitManifest.Digests[slot] &&
              Hash(Local(@"D3D12\D3D12Core.dll"))==CoreHash,"Temizlik aracının bütünlüğü doğrulanamadı.");
    }
    static void Owner(bool removing=false) {
        VerifyTools();
        Regular(Local("owned.txt"));
        // If the output folder goes offline, keep the verified in-process
        // claim and the native private marker sufficient for immediate cleanup.
        if(!removing) Regular(Journal);
        Check((removing || File.ReadAllText(Journal)==leaf) && File.ReadAllText(Local("owned.txt"))==leaf,
              "Geçici kaydın sahipliği doğrulanamadı.");
    }
    static int Manager(string args,string expected) {
        if(args=="empty") VerifyTools(); else Owner(args=="remove" && armed && ourFolder);
        string output;
        int rc=Exec("manager.exe",args,out output);
        if(rc==0) Check(output.Contains(expected),"Kayıt işleminin sonucu okunamadı.");
        return rc;
    }
    static void Empty() {
        Check(Manager("empty","K3 EMPTY apps=0")==0,"Boş bir test alanı doğrulanamadı.");
    }
    static void Arm() {
        Empty();
        Check(!File.Exists(Journal),"Önceki testin kurtarma dosyası mevcut.");
        Durable(Local("owned.txt"),leaf);
#if LAB_TRIO
        // Finish writing before any D3DSCR mutation. Closing is a rename
        // within the same directory, never a partially written final file.
        Durable(Local("seal.pending"),leaf);
#endif
        string staging=Journal+"."+leaf;
        Durable(staging,leaf);
        File.Move(staging,Journal);
        pending=true;
        Owner();
    }
    static void Remove() {
        if(!armed) return;
        for(int i=0;i<3;i++) {
            try {
                Check(Manager("remove","K3 REMOVED count=")==0,"Test kaydı kaldırılamadı.");
                Empty();
                armed=false;
                Note("K3 CLEAN verified=1 remaining=0");
                return;
            } catch(Exception) {
                Note("K3 CLEAN retry="+(i+1));
                if(i==2) throw;
                Thread.Sleep(450);
            }
        }
    }
    static void FinishJournal() {
        if(!pending) return;
        // A late child must not be able to register after the final empty check.
        // Once sealed, even a previously queued add is rejected under the native
        // exclusive marker. A mutation already holding it must finish first.
        Regular(work);
#if LAB_TRIO
        if(!File.Exists(Local("sealed.txt"))) {
            Regular(Local("seal.pending"));
            Check(File.ReadAllText(Local("seal.pending"))==leaf,"Kapanış hazırlığı geçersiz.");
            File.Move(Local("seal.pending"),Local("sealed.txt"));
        }
#else
        if(!File.Exists(Local("sealed.txt"))) Durable(Local("sealed.txt"),leaf);
#endif
        Regular(Local("sealed.txt"));
        Check(File.ReadAllText(Local("sealed.txt"))==leaf,"Kapanış kaydı geçersiz.");
        armed=true;
        Remove();
        if(ci) {
            Check(Manager("interrupt","")==14,"Kapanıştan sonra kayıt açılabildi.");
            Note("K3 CI late_writer=blocked");
        }
        Empty();
        Owner();
        File.Delete(Journal);
        pending=false;
        Say("Geçici D3DSCR kaydı kalmadığı doğrulandı.");
        Note("K3 FINAL apps=0");
    }
    static void DeleteKnown() {
        // On recovery never recursively delete a directory named by a text file.
        // Only exact synthetic payload paths may be removed. Leave unexpected files alone.
        if(!ourFolder || pending || armed || !Directory.Exists(work)) return;
        Regular(work);
        string[] dirs={"A","B","A/D3D12","B/D3D12","b0","b1","b2","b0/shaders","b1/shaders",
                       "b2/shaders","tools","D3D12"};
        foreach(string d in dirs) if(Directory.Exists(Local(d))) Regular(Local(d));
        foreach(string f in KitManifest.Files) if(f!="lab.exe") File.Delete(Local(f));
#if LAB_TRIO
        File.Delete(Local("seal.pending"));
#endif
        foreach(string f in new[]{"A/lab.exe","B/lab.exe","A/D3D12/D3D12Core.dll","B/D3D12/D3D12Core.dll",
               "D3D12/D3D12Core.dll","owned.txt","sealed.txt","tools/D3D12Core.dll","tools/D3D12StateObjectCompiler.exe",
               "tools/D3D12StateObjectCompiler.dll","tools/amdxc_compiler.dll",
               "microsoft.direct3d.d3d12.nupkg","amd.asdcompilerplugin.nupkg"}) File.Delete(Local(f));
        for(int i=0;i<BankCount;i++) foreach(string ext in new[]{".sodb",".psdb"})
            foreach(string tail in new[]{"","-shm","-wal","-journal"}) File.Delete(Local("b"+i+"/128"+ext+tail));
        Array.Reverse(dirs);
        foreach(string d in dirs) if(Directory.Exists(Local(d))) Directory.Delete(Local(d),false);
        Directory.Delete(work,false);
        ourFolder=false;
        Note("K3 CLEAN temporary_directory_removed=1");
    }
    static void Tidy() {
        for(int i=0;i<4;i++) try { DeleteKnown(); return; }
        catch(IOException) { if(i==3) throw; Thread.Sleep(300); }
    }
    static void Recover() {
        stage="Yarım kalan testin temizliği";
        Say("Önceki testin geçici kaydı denetleniyor.");
        Regular(Journal);
        Check(new FileInfo(Journal).Length==36,"Kurtarma bilgisi geçersiz.");
        Identify(File.ReadAllText(Journal));
        Owner();
        pending=ourFolder=armed=true;
        FinishJournal();
        Tidy();
        Note("K3 RECOVERED");
    }

    static long[] Snapshot(string text,string key) {
        var rows=Regex.Matches(text,@"(?m)^KIT STATS point="+key+
            @" registered=([01]) created=(\d+) psdb_miss=(\d+) total_miss=(\d+) unknown=(\d+)$");
        Check(rows.Count==1,"Cihaz sayaçları eksik.");
        var values=new long[5];
        for(int i=0;i<5;i++) values[i]=UInt32.Parse(rows[0].Groups[1+i].Value);
        return values;
    }
#if LAB_PAIR && !LAB_TRIO
    // One fresh pair of shaders per arm and group. Slots 1..3 reuse the
    // group's shader programs, so only slot 0 contributes a first-call sample.
    static void ReportPairs(string text) {
        long[] a=Snapshot(text,"before"), b=Snapshot(text,"after"), c=Snapshot(text,"delayed");
        for(int i=0;i<5;i++) Check(b[i]==c[i],"Son sayaçlar değişti.");
        Check(a[0]==b[0] && b[1]-a[1]==256,"Kayıt durumu veya çağrı sayısı tutarsız.");
        var outcome=Regex.Matches(text,@"(?m)^KIT PAIRED calls=256 groups=32 stable=1 conflicts=(\d+)$");
        var rows=Regex.Matches(text,
            @"(?m)^KIT PAIR seq=(\d+) group=(\d+) slot=([0-3]) arm=([01]) us=(\d+\.\d{3})"+
            @" registered=([01]) made=(-?\d+) miss=(-?\d+) total=(-?\d+) unknown=(-?\d+) valid=([01])$");
        Check(rows.Count==256 && outcome.Count==1,"Eşli ölçüm tamamlanmadı.");
        bool[,,] seen=new bool[32,4,2];
        decimal[][] times={new decimal[32],new decimal[32]};
        int[] spikes=new int[2];
        int conflicts=0, includedFirst=0, prevGroup=-1, prevSlot=-1, prevArm=-1;
        long[] sum=new long[4];
        for(int i=0;i<rows.Count;i++) {
            var p=rows[i].Groups;
            int g=Int32.Parse(p[2].Value), s=Int32.Parse(p[3].Value), arm=Int32.Parse(p[4].Value);
            Check(Int32.Parse(p[1].Value)==i && g<32 && !seen[g,s,arm] &&
                  (s==0 || seen[g,0,arm]) && Int32.Parse(p[6].Value)==a[0],
                  "Ölçüm sırası veya kayıt durumu değişti.");
            if(i%2==0) {
                prevGroup=g; prevSlot=s; prevArm=arm;
                if(s==0 && arm==0) includedFirst++;
            } else Check(g==prevGroup && s==prevSlot && arm!=prevArm,"Eşlerden biri eksik.");
            seen[g,s,arm]=true;
            if(s==0) {
                times[arm][g]=Decimal.Parse(p[5].Value,CultureInfo.InvariantCulture);
                if(times[arm][g]>=4000m) spikes[arm]++;
            }
            for(int k=0;k<4;k++) sum[k]+=Int64.Parse(p[7+k].Value);
            if(p[11].Value=="0") conflicts++;
        }
        for(int k=0;k<4;k++) Check(sum[k]==b[k+1]-a[k+1],"Sayaç farklarının toplamı uyuşmadı.");
        Check(includedFirst==16 && conflicts==Int32.Parse(outcome[0].Groups[1].Value),
              "Dengeli karşılaştırma doğrulanamadı.");
        if(ci) Check(a[0]==0 && sum[3]==256 && conflicts==0,"WARP kontrolü beklenen sonucu vermedi.");
        string state=ci?"WARP_ONLY":a[0]==0?"NOT_OBSERVED":
                     conflicts!=0?"COUNTER_CONFLICT":sum[3]!=0?"UNKNOWN":"OBSERVED";
        Note("K4 SUMMARY groups=32 calls=256 registered="+a[0]+" conflicts="+conflicts+" state="+state);
        for(int arm=0;arm<2;arm++) {
            Array.Sort(times[arm]);
            decimal median=(times[arm][15]+times[arm][16])/2m;
            Note("K4 FIRST arm="+arm+" n=32 median_us="+median.ToString("F4")+" ge4000="+spikes[arm]);
            Say((arm==0?"Dosyaya eklenen":"Kontrol")+" | İlk çağrı medyanı "+
                median.ToString("F2").Replace('.',',')+" µs | En az 4 ms süren "+spikes[arm]+"/32");
        }
        if(a[0]==0) Say("Varsayılan önbellek dosyası görünmedi.");
        else Say("Varsayılan önbellek dosyası görüldü.");
        if(conflicts!=0) Say("Sayaçlar "+conflicts+" çağrıda tutarsız.");
        Say("İsabet oranı hesaplanmadı. Oyun içi takılma ve FPS ölçülmedi.");
    }
#elif !LAB_PAIR
    static bool Complete(long n,long m,long t,long u,bool quality) {
        return quality && n==128 && m==0 && t==0 && u==0;
    }
    static void Measure(string side,int index,string role) {
        CheckCancel();
        bank=index;
        string text;
        Note("K3 TRIAL path="+side+" workload="+index+" role="+role);
        int rc=Exec(side+@"\lab.exe",ci?"warp-measure":"measure",out text);
        Check(rc==0 && text.Contains("KIT ADAPTER warp="+(ci?"1":"0")),"Test uygulaması ölçümü tamamlayamadı.");
        if(!ci) Check(text.Contains("KIT ABI family="+Family+" min="+minAbi+" max="+maxAbi),"Sürücü değişti.");
        long[] a=Snapshot(text,"before"),b=Snapshot(text,"after"),c=Snapshot(text,"delayed");
        long made=b[1]-a[1], miss=b[2]-a[2], total=b[3]-a[3], unknown=b[4]-a[4];
        bool stable=a[0]==b[0] && text.Contains("KIT QUALITY stable=1 ");
        for(int i=0;i<5;i++) stable &= c[i]==b[i];
        bool on=stable && a[0]==1;
        bool quality=stable && text.Contains("KIT QUALITY stable=1 per_object=1");
        var time=Regex.Match(text,@"KIT TIME median_ms=[0-9.]+ p95_ms=[0-9.]+ max_ms=([0-9.]+) total_ms=([0-9.]+)");
        Check(made==128 && time.Success,"128 grafik durumu tamamlanamadı.");
        bool matched=role=="match", disjoint=role=="other";
        bool full=on && matched && Complete(made,miss,total,unknown,quality);
        if(!stable || (on && !matched && !disjoint)) unexpected++;
        if(!matched && !disjoint && (!quality || unknown!=0 || miss!=128 || total<0 || total>128))
            uncertainControls++;
        if(matched && on) flagged++;
        if(full) consistent++;
        if(disjoint && on) {
            if(quality && miss==128 && unknown==0 && total>=0 && total<=128) contrasts++;
            if(total==128 && unknown==0) coldMissSignals++;
            if(Complete(made,miss,total,unknown,quality)) unexpected++;
        }
        if(ci) Check(!on && stable && unknown==128,"WARP kontrolü beklenen sonucu vermedi.");
        observed++;
        Note("K3 OBS role="+role+" path="+side+" workload="+index+" registered="+a[0]+" stable="+
             (stable?1:0)+" made="+made+" miss="+miss+" all_miss="+total+" unknown="+unknown+
             " full_consistent="+(full?1:0)+" ms="+time.Groups[2].Value);
        if(matched) Say("Set "+(index+1)+" | Varsayılan dosya "+
            (!stable?"belirsiz":on?"bulundu":"görünmedi")+" | 128 çağrı "+time.Groups[2].Value.Replace('.',',')+" ms");
    }
#endif
    static bool Scenario(string side,string component,int idx) {
        CheckCancel();
        Empty();
#if LAB_PAIR
        Check(side=="A" && component=="default" && idx>=0 && idx<BankCount,"Beklenmeyen test hedefi.");
        string text;
#endif
        string args=" "+side+" "+component+" "+idx+" "+compiled+" "+Profiles[idx]+(ci?" ci":"");
        armed=true;
        try {
            int code=Manager("add"+args,"K3 ADDED");
            if(code==12) {
                Say("Bu uygulama için uyumlu AMD derleme hedefi doğrulanamadı.");
                return false;
            }
            Check(code==0 && Manager("verify"+args,"K3 VERIFIED")==0,"Dosya eşlemesi doğrulanamadı.");
            if(ci && component=="default" && (idx==0 || KitNumber==5)) {
                Check(Manager("verify"+args.Replace(" A "," B "),"")==14 &&
                      Manager("verify"+args.Replace(" default "+idx+" "," default "+(1-idx)+" "),"")==14 &&
                      Manager("verify"+args.Replace(" default "," probe "),"")==14 &&
                      Manager("verify"+args,"K3 VERIFIED")==0,"Kayıt eşleştirme kontrolü başarısız.");
                Note("K3 CI rejected_wrong_path_bank_component=3");
            }
#if LAB_PAIR
            CheckCancel();
#if LAB_TRIO
            Note("K5 TRIAL path=A selected="+idx+" other="+(1-idx)+" uncompiled=2");
#else
            Note("K4 TRIAL path=A workload=0");
#endif
            int rc=Exec(@"A\lab.exe",ci?"warp-measure":"measure",out text);
#if LAB_TRIO
            Check(rc==0 && text.Contains("KIT ADAPTER warp="+(ci?"1":"0")),"Üçlü ölçüm tamamlanamadı.");
#else
            Check(rc==0 && text.Contains("KIT ADAPTER warp="+(ci?"1":"0")),"Eşli ölçüm tamamlanamadı.");
#endif
            if(!ci) Check(text.Contains("KIT ABI family="+Family+" min="+minAbi+" max="+maxAbi),"Sürücü değişti.");
#else
            if(component=="probe") Measure(side,idx,"named");
            else {
                if(idx==1) Measure("A",idx,"path");
                Measure(side,idx,"match");
                Measure(side,(idx+1)%3,"other");
                if(idx!=1) Measure("B",idx,"path");
            }
            return true;
#endif
        } finally { Remove(); }
#if LAB_PAIR
        CheckCancel();
#if LAB_TRIO
        ReportTrio(text,idx);
#else
        ReportPairs(text);
#endif
        return true;
#endif
    }
    static int Run() {
        int build=Build();
        Note("K3 BUILD windows="+build+" source="+KitManifest.Revision);
        Check(Environment.Is64BitOperatingSystem && Environment.Is64BitProcess && build>=26100,
              "64 bit Windows 11 24H2 veya daha yeni bir Windows gerekli.");
        Prepare();
        CheckCancel();
        ServicePointManager.SecurityProtocol=SecurityProtocolType.Tls12;
        Say("Microsoft DirectX araçları doğrulanıyor...");
        Acquire(false);
        CheckCancel();
        stage="Cihaz";
        string info;
        int code=Exec(@"A\lab.exe",ci?"warp-info":"info",out info);
        if(code==10 || code==11) {
            Say("Desteklenen RX 9070 XT hedefi bulunamadı. Kayıt açılmadı."); return 2;
        }
        Check(code==0 && info.Contains("KIT ADAPTER warp="+(ci?"1":"0")) &&
              Snapshot(info,"before")[0]==0,"Cihaz veya kayıtsız başlangıç doğrulanamadı.");
        if(ci) minAbi=maxAbi=PinnedAbi;
        else {
            var abi=Regex.Match(info,@"KIT ABI family=AMD_NAVI48:gfx1201 min=(\d+) max=(\d+)");
            Check(abi.Success && UInt64.TryParse(abi.Groups[1].Value,out minAbi) &&
                  UInt64.TryParse(abi.Groups[2].Value,out maxAbi) && minAbi<=maxAbi && maxAbi>0,
                  "Sürücü ABI bilgisi doğrulanamadı.");
        }
#if LAB_TRIO
        Say("Aynı derleyiciyle iki sentetik önbellek hazırlanıyor...");
        Check(MakeFiles(),"Uyumlu iki farklı dosya derlenemedi.");
        int selected=SelectTrioBank();
        Say("32 grupta üç farklı hazırlığın ilk çağrıları karşılaştırılıyor...");
#elif LAB_PAIR
        Say("Tek sentetik önbellek hazırlanıyor...");
        Check(MakeFiles(),"Uyumlu dosya derlenemedi.");
        Say("32 grupta ilk çağrılar karşılaştırılıyor...");
#else
        Say("Üç sentetik önbellek hazırlanıyor...");
        Check(MakeFiles(),"Uyumlu dosyalar derlenemedi.");
        stage="Kayıtsız kontrol";
        Measure("A",0,"before"); Measure("B",1,"before");
        Check(unexpected==0,"Başlangıç kontrolü belirsiz. Kayıt açılmadı.");
#endif
        stage="Geçici test kaydı";
        CheckCancel();
        Arm();
        if(ci) {
            armed=true;
            Check(Manager("interrupt","")==37,"Kesinti kontrolü başarısız.");
            Remove();
            Note("K3 CI interrupt_cleanup=ok");
            armed=true;
            Check(Manager("add A default 0 "+compiled+" "+Profiles[0],"")==12,
                "WARP üzerinde AMD hedefi beklenmiyor.");
            Remove();
            Note("K3 CI no_target_cleanup=ok");
            if(simulated) {
                // No live registration is left. Exercise next-start journal handling.
                pending=false; ourFolder=false;
                Note("K3 CI journal_only=1");
                return 0;
            }
        }
#if LAB_TRIO
        if(!Scenario("A","default",selected)) return 2;
#elif LAB_PAIR
        if(!Scenario("A","default",0)) return 2;
#else
        if(!Scenario("A","probe",0)) return 2;
        for(int i=0;i<3;i++) if(!Scenario(i==1?"B":"A","default",i)) return 2;
        Measure("A",0,"after"); Measure("B",1,"after");
        Check(observed==14,"Eksik ölçüm.");
        string state=ci?"WARP_ONLY":unexpected!=0?"CONFLICT":
                     flagged==0?"NOT_OBSERVED":flagged<3?"PARTIAL":
                     consistent==3 && contrasts==3 && uncertainControls==0?"CONTROLLED_HITS":"DEFAULT_OBSERVED";
        Note("K3 SUMMARY runs="+observed+" flagged="+flagged+" matching_consistent="+consistent+
             " verified_misses="+contrasts+" other_total_miss_128="+coldMissSignals+" uncertain_controls="+
             uncertainControls+" anomalies="+unexpected+" state="+state);
        if(!ci) {
            Say("Doğru yolda varsayılan dosyanın göründüğü deneme sayısı "+flagged+"/3.");
            if(unexpected!=0) Say("Kontroller tutarsız. Otomatik kullanım doğrulanamadı.");
            else if(flagged!=0 && state!="CONTROLLED_HITS") Say("Dosya görüldü. Kesin isabet oranı belirsiz.");
            Say("Oyun içi takılma ve FPS ölçülmedi.");
        }
#endif
        return 0;
    }
}
