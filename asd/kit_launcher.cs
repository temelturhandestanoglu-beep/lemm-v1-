// Turkish standalone launcher, .NET Framework 4.8, x64. No registry or game access.
// Test data manifest is generated at build time. Only two pinned NuGet packages may
// be downloaded. Compiler output is filtered before writing the user-visible log.
using System;
using System.IO;
using System.IO.Compression;
using System.Text;
using System.Text.RegularExpressions;
using System.Diagnostics;
using System.Net;
using System.Globalization;
using System.Security.Cryptography;
using System.Collections.Generic;
using System.Threading;
using System.Runtime.InteropServices;

internal static class Test {
    const string Family = "AMD_NAVI48:gfx1201";
    const ulong PinnedAbi = 9007201353795546UL;
    const string Sdk = "1.621.0", Amd = "32.0.32029.2010";
    const string Soc = "tools\\D3D12StateObjectCompiler.exe";
    const string SdkHash = "560fb6b1904812529fb505a71840674ec1f34bbe48fba47729170370cdaf0141";
    const string AmdHash = "bbfd286a8da8e0dc7324224576c755ce4403d2697e8231f2222d6a99d7be71f9";
    static readonly string Home = AppDomain.CurrentDomain.BaseDirectory;
    static string work, filename, stage = "Başlangıç";
    static StreamWriter log;
    static bool ci;
    static ulong minAbi, maxAbi, compiled;
    static int bank, runs, uncertain;
    static readonly int[,] Order=new int[,]{{128,8,0},{8,0,128},{0,128,8}};
    static string results = "";

    [DllImport("ntdll.dll", CharSet=CharSet.Unicode)]
    static extern int RtlGetVersion(IntPtr version);
    static int Build() {
        IntPtr block = Marshal.AllocHGlobal(284);
        try {
            Marshal.WriteInt32(block, 284);
            return RtlGetVersion(block) == 0 ? Marshal.ReadInt32(block, 12) : 0;
        } finally { Marshal.FreeHGlobal(block); }
    }
    static void Note(string text) {
        if (log != null) log.WriteLine(text);
    }
    static void Say(string text) { Console.WriteLine(text); Note(text); }
    static void Check(bool ok, string msg) { if (!ok) throw new InvalidDataException(msg); }
    static string Local(string relative) { return Path.Combine(work, relative); }
    static string Hash(string path) {
        using (SHA256 h = SHA256.Create())
        using (FileStream s = File.OpenRead(path)) {
            return BitConverter.ToString(h.ComputeHash(s)).Replace("-", "").ToLowerInvariant();
        }
    }
    static void Prepare() {
        stage = "Paket denetimi";
        work = Path.Combine(Path.GetTempPath(), "Lemmylevni-ASD-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(work);
        foreach (string sub in new [] { "b0/shaders", "b1/shaders", "b2/shaders", "D3D12", "tools" }) Directory.CreateDirectory(Local(sub));
        for (int i=0; i<KitManifest.Files.Length; i++) {
            string file = KitManifest.Files[i];
            string src = Path.Combine(Home, "Veri", file);
            Check(File.Exists(src), "Veri eksik. ZIP içeriğinin tamamını aynı klasöre çıkar.");
            File.Copy(src, Local(file), false);
            Check(Hash(Local(file)) == KitManifest.Digests[i], "Paketin bütünlük denetimi başarısız. Dosya bozuk veya değişmiş.");
        }
        Check(KitManifest.Files.Length == 67, "Eksik dosya listesi.");
        Note("KIT INTEGRITY files=67 ok");
    }
    static void Extract(ZipArchive zip, string file, string dest) {
        ZipArchiveEntry entry = zip.GetEntry("build/native/bin/x64/" + file);
        Check(entry != null, "Resmî pakette bileşen bulunamadı.");
        using (Stream data = entry.Open())
        using (FileStream outp = new FileStream(Local(dest), FileMode.CreateNew, FileAccess.Write)) data.CopyTo(outp);
    }
    static void Acquire(bool amd) {
        string name = amd ? "amd.asdcompilerplugin" : "microsoft.direct3d.d3d12";
        string ver = amd ? Amd : Sdk;
        stage = "NuGet " + name + " " + ver;
        Say(amd ? "Uyumlu AMD derleyicisi indiriliyor (yaklaşık 51 MB)..." : "Microsoft DirectX araçları indiriliyor (yaklaşık 36 MB)...");
        string url = "https://api.nuget.org/v3-flatcontainer/" + name + "/" + ver + "/" + name + "." + ver + ".nupkg";
        string dest = Local(name + ".nupkg");
        HttpWebRequest req = (HttpWebRequest)WebRequest.Create(url);
        req.Timeout = 90000;
        req.ReadWriteTimeout = 90000;
        req.AllowAutoRedirect = false;
        using (WebResponse response = req.GetResponse())
        using (Stream input = response.GetResponseStream())
        using (FileStream output = new FileStream(dest, FileMode.CreateNew, FileAccess.Write)) {
            byte[] buf = new byte[65536];
            int read;
            while ((read = input.Read(buf,0,buf.Length)) > 0) {
                Check(output.Length + read <= 66000000, "Beklenenden büyük paket.");
                output.Write(buf,0,read);
            }
        }
        string hash = Hash(dest);
        Check(hash == (amd ? AmdHash : SdkHash), "Resmî paket SHA-256 değeri eşleşmedi. Çalıştırılmadı.");
        Note("KIT PACKAGE " + name + " " + ver + " sha256=" + hash);
        using (FileStream stream = File.OpenRead(dest))
        using (ZipArchive zip = new ZipArchive(stream,ZipArchiveMode.Read)) {
            if (amd) Extract(zip, "amdxc_compiler.dll", "tools\\amdxc_compiler.dll");
            else {
                Extract(zip, "D3D12Core.dll", "D3D12\\D3D12Core.dll");
                Extract(zip, "D3D12Core.dll", "tools\\D3D12Core.dll");
                Extract(zip, "D3D12StateObjectCompiler.exe", Soc);
                Extract(zip, "D3D12StateObjectCompiler.dll", "tools\\D3D12StateObjectCompiler.dll");
            }
        }
        File.Delete(dest);
    }
    static int Exec(string program, string args, out string output) {
        Note("KIT EXEC " + program + " " + args);
        using (Process p = new Process()) {
            p.StartInfo = new ProcessStartInfo(Local(program), args) {
                WorkingDirectory = program=="lab.exe" ? Local("b"+bank) : work, UseShellExecute = false, CreateNoWindow = true,
                RedirectStandardOutput = true, RedirectStandardError = true
            };
            var watch = Stopwatch.StartNew();
            p.Start();
            var stdout = p.StandardOutput.ReadToEndAsync();
            var stderr = p.StandardError.ReadToEndAsync();
            if (!p.WaitForExit(120000)) {
                try { p.Kill(); p.WaitForExit(5000); } catch (Exception) {}
                throw new TimeoutException();
            }
            output = (stdout.Result + "\n" + stderr.Result).Replace("\r","").Replace("\0","");
            Note(String.Format("KIT EXIT code=0x{0:X8} elapsed_ms={1}",p.ExitCode,watch.ElapsedMilliseconds));
            foreach (string s in output.Split('\n')) {
                // Only our native program emits KIT lines. Do not include paths,
                // driver DLL names, computer name, login or adapter GUID.
                if (program == "lab.exe" && s.StartsWith("KIT ") && !s.Contains("\\") && !s.Contains("/")) Note(s);
            }
            return p.ExitCode;
        }
    }
    static string Field(string txt,string field) {
        Match m = Regex.Match(txt,@"(?m)^[ \t]*"+Regex.Escape(field)+@":[ \t]*([^\n]*)$");
        return m.Success ? m.Groups[1].Value.Trim() : "";
    }
    static int Adapter(string list) {
        int chosen = -1;
        foreach (Match m in Regex.Matches(list,@"(?ms)^([0-9]+):[ \t]*\n(.*?)(?=^[0-9]+:[ \t]*\n|\z)")) {
            string section=m.Groups[2].Value;
            if (Field(section,"Description").IndexOf("9070 XT", StringComparison.OrdinalIgnoreCase)<0 ||
                Field(section,"Adapter Family") != Family) continue;
            if (chosen >= 0) return -1;
            chosen = int.Parse(m.Groups[1].Value);
        }
        return chosen;
    }
    static bool Compile(string option, int size) {
        string text;
        string stem = "b"+bank+"\\"+size;
        string outFile = stem + ".psdb";
        if (File.Exists(Local(outFile))) File.Delete(Local(outFile));
        int rc = Exec(Soc, "compile " + option + " " + stem + ".sodb " + outFile, out text);
        ulong abi;
        bool valid = UInt64.TryParse(Field(text,"ABI Version"), out abi);
        string version=Field(text,"Compiler Version");
        string profile=Field(text,"Application Profile Version");
        Note("KIT COMPILE pso=" + size + " abi=" + abi + " target_ok=" + (Field(text,"Adapter Family")==Family) +
             " compiler=" + (Regex.IsMatch(version,@"^[0-9.]+$") ? version:"?") +
             " profile=" + (Regex.IsMatch(profile,@"^[0-9.]+$") ? profile:"?"));
        if (rc!=0 || !valid || Field(text,"Adapter Family")!=Family || abi<minAbi || abi>maxAbi ||
            (compiled!=0 && compiled!=abi) || !text.Contains("Create PSO: " + size + " (0 failed)") ||
            Field(text,"Exe Filename")!="lab.exe" || Field(text,"Name")!="LemmylevniASD" ||
            Field(text,"Engine Name")!="Lab" || Field(text,"Version")!="1.0.0.0" ||
            Field(text,"Engine Version")!="1.0.0.0" ||
            !File.Exists(Local(outFile)) || new FileInfo(Local(outFile)).Length < 4096) return false;
        compiled=abi;
        Note("KIT PSDB size=" + new FileInfo(Local(outFile)).Length + " sha256=" + Hash(Local(outFile)));
        return true;
    }
    static bool Pair(string option) {
        compiled=0;
        for (int b=0; b<3; b++) {
            bank=b;
            Note("KIT BUILD_SET bank="+bank);
            if (!Compile(option,8) || !Compile(option,128)) return false;
        }
        bank=0;
        return true;
    }
    static bool MakeFiles() {
        stage = "Yerel derleyici";
        string list;
        int rc = Exec(Soc,"list --adapters",out list);
        int index=rc==0?Adapter(list):-1;
        Note("KIT LOCAL compiler_index=" + index);
        if (!ci && index>=0 && Pair("--adapter " + index)) return true;
        if (minAbi>PinnedAbi || maxAbi<PinnedAbi) return false;
        Acquire(true);
        stage="AMD derleyicisi";
        return Pair("--plugin tools\\amdxc_compiler.dll --adapter-family " + Family + " --abi " + PinnedAbi);
    }

    // Validate independently of the native probe. Inconsistent counters make
    // attribution unavailable, not the elapsed time or remaining trials.
    static string Attribution(int n, bool warp, string output) {
        Match m=Regex.Match(output,@"KIT RESULT mode=(control|file) warp=(0|1) created=128 psdb_miss=(\d+) total_miss=(\d+) unknown=(\d+) psdb_hits=(NA|\d+) state=(\w+)");
        if(!m.Success || m.Groups[1].Value!=(n==0?"control":"file") ||
            m.Groups[2].Value!=(warp?"1":"0")) return null;
        string state=m.Groups[7].Value;
        long missed,total,u,h;
        if(!Int64.TryParse(m.Groups[3].Value,out missed) || !Int64.TryParse(m.Groups[4].Value,out total)
          || !Int64.TryParse(m.Groups[5].Value,out u) || !Int64.TryParse(m.Groups[6].Value,out h)
          || missed>128 || total>missed || u>=128 || h>n || h+missed+u!=128 ||
          state!=(u==0?"consistent":"partial")) return null;
        return "PSDB isabeti " + h + ", ıskalama " + missed + ", belirsiz " + u;
    }
    static void CounterTest() {
        const string a="KIT RESULT mode=file warp=0 created=128 psdb_miss=";
        const string b=" total_miss=120 unknown=0 psdb_hits=";
        int seen=0,valid=0;
        for(int i=0;i<3;i++) for(int j=0;j<3;j++) {
            int n=Order[i,j];
            string record=n==128 ? a+"0 total_miss=0 unknown=0 psdb_hits=128 state=consistent" :
                n==8 ? a+"0"+b+"NA state=conflict" :
                a.Replace("file","control")+"128"+b+"0 state=consistent";
            if (Attribution(n,false,record)!=null) valid++;
            seen++;
        }
        Check(seen==9 && valid==6 && Attribution(8,false,a+"120"+b+"8 state=consistent")!=null &&
            Attribution(8,false,a+"0"+b+"128 state=consistent")==null &&
            Attribution(128,false,a+"0"+b+"128 state=consistent")==null &&
            Attribution(0,false,a.Replace("file","control")+"0 total_miss=0 unknown=0 psdb_hits=128 state=consistent")==null &&
            Attribution(128,false,a+"0 total_miss=0 unknown=128 psdb_hits=NA state=unknown")==null,"counter regression");
        Note("KIT MOCK counter_conflicts=3 rows=9 valid=6 PASS");
    }
    static int Measure(int n,int order, bool warp) {
        string output;
        int rc=Exec("lab.exe",(warp?"warp-measure ":"measure ")+n+" "+(n==0 ? 0UL : compiled)+" "+order, out output);
        // An attribution-only error in one subprocess must not abort the other conditions.
        if (rc!=0) {
            Note("KIT BLOCK size=" + n + " rc=" + rc);
            return rc;
        }
        Match time=Regex.Match(output,@"KIT TIME median_ms=([0-9.]+) p95_ms=([0-9.]+) max_ms=([0-9.]+) total_ms=([0-9.]+)");
        if (!time.Success) return 13;
        string detail=Attribution(n,warp,output);
        if(detail==null) uncertain++;
        runs++;
        string line="Set " + (bank+1) + " / " + n + " kayıt  |  " + time.Groups[4].Value + " ms  |  " +
            (detail ?? "İsabet belirsiz, süre kaydedildi.");
        Say(line);
        results+=line+Environment.NewLine;
        return 0;
    }
    static int Control(string reason) {
        Say("Karşılaştırma yapılamadı. " + reason);
        stage="Kontrol ölçümü";
        bank=0;
        int rc=Measure(0,0,false);
        if (rc!=0) Say("Kontrol ölçümü de alınamadı. Kod " + rc);
        Say("Sonuç belirsiz. PSDB kullanımı hakkında karar verilemedi.");
        return 2;
    }
    static int Run() {
        int build=Build();
        Note("KIT BUILD windows=" + build + " source=" + KitManifest.Revision);
        Check(Environment.Is64BitOperatingSystem && Environment.Is64BitProcess && build>=26100,
            "Bu test için 64 bit Windows 11 24H2 veya daha yeni bir Windows gerekiyor.");
        Prepare();
        ServicePointManager.SecurityProtocol=SecurityProtocolType.Tls12;
        Acquire(false);
        stage="Cihaz ve sürücü kontrolü";
        Say("DirectX 12 ve sürücü desteği denetleniyor...");
        string info;
        int code=Exec("lab.exe",ci?"warp-info":"info",out info);
        if (ci) {
            Check(code==0 && info.Contains("KIT ADAPTER warp=1"),"CI WARP adapter");
            minAbi=maxAbi=PinnedAbi;
            Check(MakeFiles(),"CI build");
            CounterTest();
            for (bank=0;bank<3;bank++) {
                Check(Measure(0,0,true)==0 && Measure(0,1,true)==0 && Measure(0,2,true)==0,"CI WARP control");
                foreach (int n in new []{8,128}) {
                    int status=Measure(n,0,true);
                    Check(status==11 || status==12,"CI WARP must not load AMD file");
                }
            }
            bank=0;
            Check(runs==9 && uncertain==9,"CI WARP is not an AMD hit");
            string unused;
            Check(Exec("lab.exe","info",out unused)==10, "CI native AMD must be absent");
            Check(Exec("lab.exe","warp-measure 7 0 0",out unused)==14, "CI invalid coverage");
            Check(Exec("lab.exe","measure 8 0 0",out unused)==14, "CI invalid ABI");
            Check(Exec("lab.exe","measure 0 0 3",out unused)==14, "CI invalid order");
            Check(Adapter("0:\n Description: other\n1:\n Description: AMD Radeon RX 9070 XT\n Adapter Family: "+Family+"\n")==1 &&
                Adapter("0:\n Description: AMD Radeon RX 9070 XT\n Adapter Family: AMD_NAVI31:gfx1100\n")==-1,"CI adapter matching");
            Say("KIT CI PASS synthetic only");
            return 0;
        }
        if(code==10) {
            Say("Uyumlu tek bir RX 9070 XT ve NAVI48 hedefi doğrulanamadı. Başka kart kullanılmadı.");
            return 2;
        }
        if(code==11 && info.Contains("KIT ADAPTER warp=0")) return Control("Sürücü shader önbelleği ABI desteğini bildirmedi.");
        Check(code==0 && info.Contains("KIT ADAPTER warp=0"),"RX 9070 XT üzerinde D3D12 başlatılamadı.");
        var abi=Regex.Match(info,@"KIT ABI family=AMD_NAVI48:gfx1201 min=(\d+) max=(\d+)");
        Check(abi.Success && UInt64.TryParse(abi.Groups[1].Value,out minAbi) &&
              UInt64.TryParse(abi.Groups[2].Value,out maxAbi) && minAbi<=maxAbi && maxAbi>0,
              "Sürücünün ABI bilgisi doğrulanamadı.");
        bool direct=info.Contains("KIT CAP explicit=1 abi=1");
        Say("RX 9070 XT doğrulandı. 8 ve 128 kayıtlı dosyalar hazırlanıyor...");
        if(!MakeFiles()) return Control("Uyumlu bir AMD derleyicisi bulunamadı veya dosyalar doğrulanamadı.");
        Say("Üç set için altı önbellek derlendi.");
        if(!direct) return Control("Sürücü bu cihazda doğrudan PSDB dosyası açmayı desteklemiyor.");
        stage="Üçlü karşılaştırma";
        int incomplete=0;
        for(int i=0;i<3;i++) {
            bank=i;
            for(int j=0;j<3;j++) {
                int n=Order[i,j];
                Note("KIT TRIAL bank="+i+" position="+j+" coverage="+n+" first_in_set="+(j==0?1:0));
                int rc=Measure(n,i,false);
                if(rc!=0) {
                    Say(n+" kayıtlı deneme tamamlanamadı. Kod "+rc+".");
                    if(rc!=11 && rc!=12 && rc!=13) {
                        Say("Cihaz veya işlem hatası. Test güvenli biçimde durduruldu.");
                        return 2;
                    }
                    incomplete++;
                }
            }
        }
        Check(runs+incomplete==9,"Eksik çalışma.");
        Say("Süre ölçümü " + runs + "/9. İsabet bilgisi belirsiz ölçüm sayısı " + uncertain + ".");
        Say("Bu test oyun içi takılmayı veya FPS değerini ölçmez.");
        Note("KIT COMPLETE runs="+runs+" uncertain="+uncertain+" incomplete="+incomplete);
        return incomplete==0 ? 0 : 2;
    }
    static void OpenReport() {
        for (int i=0;i<=99;i++) {
            string name = "ASD-SONUC-2" + (i==0?"":"-"+i) + ".txt";
            string path=Path.Combine(Home,name);
            if (File.Exists(path)) continue;
            log = new StreamWriter(new FileStream(path,FileMode.CreateNew,FileAccess.Write,FileShare.Read),new UTF8Encoding(true));
            log.AutoFlush=true;
            filename=name;
            return;
        }
        throw new IOException();
    }
    static int Main(string[] args) {
        Thread.CurrentThread.CurrentCulture=CultureInfo.InvariantCulture;
        Console.OutputEncoding=new UTF8Encoding(false);
        ci=args.Length==1 && args[0]=="--ci-warp" && Environment.GetEnvironmentVariable("GITHUB_ACTIONS")=="true";
        if (args.Length!=0 && !ci) return 3;
        int rc=1;
        Console.WriteLine("Lemmylevni   /   RX 9070 XT   /   ASD karşılaştırma testi 2\n");
        if(!ci) {
            Console.WriteLine("Oyun açılmaz. Önbellek silinmez. Sonuç otomatik gönderilmez.");
            Console.WriteLine("Microsoft DirectX paketi ve gerekirse AMD derleyicisi NuGet'ten");
            Console.WriteLine("indirilir. Lisans bağlantıları OKU.txt içinde. Yaklaşık 36–87 MB.");
            Console.WriteLine("Koşulları kabul edip başlamak için E yaz ve Enter'a bas. Diğer girişler iptal eder.");
            if (!String.Equals(Console.ReadLine(), "E",StringComparison.OrdinalIgnoreCase)) return 0;
        }
        try {
            OpenReport();
            Say("Lemmylevni ASD / " + (ci?"CI WARP kontrolü":"RX 9070 XT sentetik ölçüm"));
            rc=Run();
        } catch (Exception ex) {
            string why = ex is InvalidDataException ? ex.Message :
                ex is WebException ? "Resmî NuGet indirmesi tamamlanamadı. " + ((WebException)ex).Status :
                ex is TimeoutException ? "İşlem zaman aşımına uğradı." :
                ex is UnauthorizedAccessException ? "Yazma izni yok. ZIP içeriğini kullanıcı klasörüne çıkar." :
                "İşlem tamamlanamadı.";
            Say(stage + " | " + why);
            Note("KIT ERROR type=" + ex.GetType().Name + " hr=0x" + ex.HResult.ToString("X8"));
            rc=1;
        } finally {
            if(work!=null && Directory.Exists(work)) {
                for(int i=0;i<5 && Directory.Exists(work);i++) {
                    try { Directory.Delete(work,true); } catch(Exception) { Thread.Sleep(350); }
                }
                if(Directory.Exists(work)) {
                    Say("Geçici dosyaların bir bölümü kaldı. Klasör adı " + Path.GetFileName(work));
                    rc=1;
                } else Note("KIT CLEAN temporary_directory_removed=1");
            }
            if(log!=null) {
                if (results.Length>0) Note("\nÖlçüm özeti\n"+results);
                Note("KIT END exit="+rc);
                log.Dispose();
                Console.WriteLine("\nSonuç bu klasöre kaydedildi. Paylaşılacak dosya " + filename);
            }
            if(!ci) { Console.WriteLine("Kapatmak için Enter'a bas."); Console.ReadLine(); }
        }
        return rc;
    }
}
