// Synthetic-only temporary user registration test. No game access.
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

internal static partial class Test {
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
    static int bank;
#if LAB_TRIO
    const int KitNumber=5, BankCount=2, FileCount=200;
#elif LAB_PAIR
    const int KitNumber=4, BankCount=1, FileCount=135;
#else
    const int KitNumber=3, BankCount=3, FileCount=65;
#endif
    static readonly string[] Profiles = new string[BankCount];
    const string CoreHash = "156098a8827828f378fc62d1a148b44cd062429e7dec14f109540f7b5b2048df";
    static string leaf;
    static bool ourFolder, armed, pending;
    static readonly string Journal = Path.Combine(Home, "ASD-KURTARMA-"+KitNumber+".txt");
    static volatile bool cancel;
    static bool logFault;
    static void CheckCancel() {
        if(cancel) throw new OperationCanceledException();
        Check(!logFault,"Sonuç dosyasına yazılamadı. Yeni ölçüm başlatılmadı.");
    }
    static void Regular(string path) {
        Check((File.GetAttributes(path) & FileAttributes.ReparsePoint)==0,"Yönlendirilmiş dosya veya klasör.");
    }
    static void Durable(string path,string value) {
        using(FileStream f=new FileStream(path,FileMode.CreateNew,FileAccess.Write,FileShare.None)) {
            byte[] b=Encoding.ASCII.GetBytes(value);
            f.Write(b,0,b.Length);
            f.Flush(true);
        }
    }
    [DllImport("kernel32.dll",CharSet=CharSet.Unicode,ExactSpelling=true)]
    static extern uint GetLongPathNameW(string path,StringBuilder output,uint capacity);
    static void Identify(string name) {
        Check(Regex.IsMatch(name,@"\AASDT[0-9a-f]{32}\z"),"Geçersiz kurtarma kaydı.");
        leaf=name;
        StringBuilder root=new StringBuilder(32768);
        uint length=GetLongPathNameW(Path.GetTempPath(),root,32768);
        Check(length>0 && length<32768,"Geçici klasör yolu doğrulanamadı.");
        work=Path.Combine(root.ToString(),name);
    }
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
        if(log==null || logFault) return;
        try { log.WriteLine(text); } catch(Exception) { logFault=true; }
    }
    static void Say(string text) {
        Note(text);
        try { Console.WriteLine(text); } catch(IOException) {}
    }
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
        Identify("ASDT"+Guid.NewGuid().ToString("N"));
        Check(!Directory.Exists(work)&&!File.Exists(work),"Geçici klasör kullanımda.");
        Directory.CreateDirectory(work);
        Regular(work);
        ourFolder=true;
        foreach(string sub in new [] { "A/D3D12","B/D3D12","b0/shaders","b1/shaders","b2/shaders","D3D12","tools" })
            Directory.CreateDirectory(Local(sub));
        for(int i=0;i<KitManifest.Files.Length;i++) {
            string file=KitManifest.Files[i];
            string src=Path.Combine(Home,"Veri",file);
            Check(File.Exists(src),"Veri eksik. ZIP içeriğini tek klasöre çıkar.");
            if(file=="lab.exe") {
                foreach(string copy in new[]{"A/lab.exe","B/lab.exe"}) {
                    File.Copy(src,Local(copy),false);
                    Check(Hash(Local(copy))==KitManifest.Digests[i],"Test dosyası değişmiş.");
                }
            } else {
                File.Copy(src,Local(file),false);
                Check(Hash(Local(file))==KitManifest.Digests[i],"Test dosyası değişmiş.");
            }
        }
        Check(KitManifest.Files.Length==FileCount,"Eksik dosya listesi.");
        Note("K3 INTEGRITY files="+FileCount+" reader_copies=2 ok");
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
        if(!amd) {
            string core=Local(@"D3D12\D3D12Core.dll");
            Check(Hash(core)==CoreHash,"DirectX çalışma zamanı doğrulanamadı.");
            foreach(string side in new[]{"A","B"}) File.Copy(core,Local(side+@"\D3D12\D3D12Core.dll"),false);
        }
    }
    static int Exec(string program, string args, out string output) {
        Note("KIT EXEC " + program + " " + args);
        using (Process p = new Process()) {
            p.StartInfo = new ProcessStartInfo(Local(program), args) {
#if LAB_TRIO
                // All three workloads read the same shader folder, independent of registration.
                WorkingDirectory = program.EndsWith("lab.exe",StringComparison.Ordinal) ? Local("b0") : work, UseShellExecute = false, CreateNoWindow = true,
#else
                WorkingDirectory = program.EndsWith("lab.exe",StringComparison.Ordinal) ? Local("b"+bank) : work, UseShellExecute = false, CreateNoWindow = true,
#endif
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
                if ((program.EndsWith("lab.exe",StringComparison.Ordinal) && s.StartsWith("KIT ") || program=="manager.exe" && s.StartsWith("K3 ")) && !s.Contains("\\") && !s.Contains("/")) Note(s);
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
        if(!Regex.IsMatch(profile,@"^[0-9]{1,5}(\.[0-9]{1,5}){3}$")) return false;
#if LAB_TRIO
        if(!Regex.IsMatch(version,@"^[0-9]{1,5}(\.[0-9]{1,5}){3}$") || abi==0) return false;
        CompilerVersions[bank]=version;
#endif
        Profiles[bank]=profile;
        compiled=abi;
        Note("KIT PSDB size=" + new FileInfo(Local(outFile)).Length + " sha256=" + Hash(Local(outFile)));
        return true;
    }
    static bool CompileBanks(string option) {
        compiled=0;
        for (int b=0; b<BankCount; b++) {
            bank=b;
            Note("KIT BUILD_SET bank="+bank);
            CheckCancel();
            if (!Compile(option,128)) return false;
        }
        bank=0;
#if LAB_TRIO
        if(!ComparableOutputs()) return false;
#endif
        return true;
    }
    static bool MakeFiles() {
        stage = "Yerel derleyici";
        string list;
        int rc = Exec(Soc,"list --adapters",out list);
        int index=rc==0?Adapter(list):-1;
        Note("KIT LOCAL compiler_index=" + index);
#if LAB_TRIO
        // Avoid a second compilation of just one bank if the local compiler
        // starts but fails. The plugin is still used if no local adapter exists.
        if(!ci && index>=0) return CompileBanks("--adapter " + index);
#else
        if (!ci && index>=0 && CompileBanks("--adapter " + index)) return true;
#endif
        if (minAbi>PinnedAbi || maxAbi<PinnedAbi) return false;
        Acquire(true);
        stage="AMD derleyicisi";
        return CompileBanks("--plugin tools\\amdxc_compiler.dll --adapter-family " + Family + " --abi " + PinnedAbi);
    }

    static void OpenReport() {
        for(int i=0;i<=99;i++) {
            string name="ASD-SONUC-"+KitNumber+(i==0?"":"-"+i)+".txt";
            string path=Path.Combine(Home,name);
            if(File.Exists(path)) continue;
            log=new StreamWriter(new FileStream(path,FileMode.CreateNew,FileAccess.Write,FileShare.Read),new UTF8Encoding(true));
            log.AutoFlush=true;
            filename=name;
            return;
        }
        throw new IOException();
    }
    static int Start(string[] args) {
        bool only=args.Length==1 && args[0]=="--temizle";
        simulated=args.Length==1 && args[0]=="--ci-journal";
#if LAB_TRIO
        swap=args.Length==1 && args[0]=="--ci-swap";
        ci=args.Length==1 && (args[0]=="--ci-warp" || simulated || swap)
#else
        ci=args.Length==1 && (args[0]=="--ci-warp" || simulated)
#endif
           && Environment.GetEnvironmentVariable("GITHUB_ACTIONS")=="true"
           && Environment.GetEnvironmentVariable("RUNNER_ENVIRONMENT")=="github-hosted"
           && Environment.GetEnvironmentVariable("GITHUB_REF")=="refs/heads/arastirma/asd";
        if(args.Length!=0 && !ci && !only) return 3;
        Console.CancelKeyPress+=delegate(object sender,ConsoleCancelEventArgs e){e.Cancel=true;cancel=true;};
        int rc=1;
        try {
            if(only || File.Exists(Journal)) {
                if(!File.Exists(Journal)) { Console.WriteLine("Bekleyen test kaydı yok."); return 0; }
                // A full disk or exhausted report names must not prevent recovery.
                try { OpenReport(); } catch(Exception) { logFault=true; }
                Recover();
                Say("Kurtarma tamamlandı. Yeni ölçüm başlatılmadı.");
                rc=0;
            } else {
                if(!ci) {
                    Console.WriteLine("RX 9070 XT   /   Otomatik shader önbelleği testi "+KitNumber);
#if LAB_TRIO
                    Console.WriteLine("İki dosya derlenir. Yalnızca rastgele seçilen dosya geçici olarak kaydedilir.");
                    Console.WriteLine("Üçüncü grup önceden derlenmez. Tek süreçte 32 üçlü karşılaştırma yapılır.");
                    Console.WriteLine("Sürücü önbelleği temizlenmez. İlk çalıştırmanın sonucunu sakla.");
#elif LAB_PAIR
                    Console.WriteLine("Tek süreçte 32 eşli karşılaştırma yapılır. İlk çalıştırmanın sonucunu sakla.");
                    Console.WriteLine("Sürücü önbelleği temizlenmez. Tekrar denersen önceki çalıştırma süreleri etkileyebilir.");
#endif
                    Console.WriteLine("Oyun ve mod açılmaz. Yalnızca sentetik test uygulaması için geçici");
                    Console.WriteLine("kullanıcı kaydı oluşturulur. Kayıt test sonunda silinir ve doğrulanır.");
                    Console.WriteLine("Zorla kapatırsan aynı klasörden tekrar açarak temizliği tamamla.");
                    Console.WriteLine("Microsoft ve gerekirse AMD araçları NuGet'ten indirilir (36–87 MB).");
                    Console.WriteLine("Sonuç otomatik gönderilmez. Lisanslar OKU.txt dosyasında.");
                    Console.WriteLine("Kabul ediyorsan E yazıp Enter'a bas. Diğer girişler iptal eder.");
                    if(!String.Equals(Console.ReadLine(),"E",StringComparison.OrdinalIgnoreCase)) return 0;
                }
                OpenReport();
                Say("Lemmylevni ASD "+KitNumber+" / "+(ci?"CI WARP kontrolü":"RX 9070 XT sentetik test"));
                rc=Run();
            }
        } catch(Exception ex) {
            string why=ex is InvalidDataException?ex.Message:
                ex is OperationCanceledException?"İptal edildi.":
                ex is WebException?"Resmî indirme tamamlanamadı. "+((WebException)ex).Status:
                ex is TimeoutException?"Zaman aşımı.":
                ex is UnauthorizedAccessException?"Yazma izni yok. Kendi kullanıcı klasörünü kullan.":
                "İşlem tamamlanamadı.";
            Say(stage+" | "+why);
            if(File.Exists(Journal)) Say("Temizlik doğrulanana kadar bu klasörü ve geçici dosyaları koru.");
            Note("K3 ERROR type="+ex.GetType().Name+" hr=0x"+ex.HResult.ToString("X8"));
            rc=1;
        } finally {
            try {
                FinishJournal();
                Tidy();
            } catch(Exception e) {
                Note("K3 CLEAN failure="+e.GetType().Name);
                Say(pending || armed ? "Temizlik doğrulanamadı. Klasörü silme. TEST-BASLAT.exe’yi yeniden aç." :
                    "Bazı geçici dosyalar kaldı. Sonuç dosyasını koru.");
                rc=1;
            }
            if(log!=null) {
                Note("K3 END exit="+rc);
                try { log.Dispose(); } catch(Exception) { logFault=true; }
                log=null;
                if(!logFault) Say("Sonuç dosyası "+filename);
            }
            if(logFault) { Say("Sonuç dosyası tam olarak yazılamadı."); rc=1; }
            if(!ci && !only && (filename!=null || logFault)) { Say("Kapatmak için Enter'a bas."); Console.ReadLine(); }
        }
        return rc;
    }
    static int Main(string[] args) {
        Thread.CurrentThread.CurrentCulture=CultureInfo.InvariantCulture;
        Console.OutputEncoding=new UTF8Encoding(false);
        using(var mutex=new Mutex(false,@"Local\Lemmylevni-ASD3-566e1848-d368-4cb9-9044-395b2426530c")) {
            try { if(!mutex.WaitOne(0)) { Console.WriteLine("Test zaten açık."); return 4; } }
            catch(AbandonedMutexException) { }
            try { return Start(args); }
            finally { mutex.ReleaseMutex(); }
        }
    }
}
