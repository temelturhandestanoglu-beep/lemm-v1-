param([string]$Csv = '')
$ErrorActionPreference = 'Stop'
if (!$Csv) {
    Add-Type -AssemblyName System.Windows.Forms
    $pick = New-Object System.Windows.Forms.OpenFileDialog
    $pick.Title = 'OptiScaler64 klasöründen bir XeFG kaydı seçin'
    $pick.Filter = 'XeFG günlükleri|XeFG-*.csv'
    if ($pick.ShowDialog() -ne 'OK') { exit 0 }
    $Csv = $pick.FileName
}
$Csv = (Resolve-Path -LiteralPath $Csv).ProviderPath
Add-Type -TypeDefinition @'
using System;
using System.IO;
using System.Collections.Generic;
using System.Globalization;
using System.Text;

public static class E4Report
{
    class Group
    {
        public int pairs, applied, jumps, vrr, bad, lagSamples;
        public readonly SortedDictionary<string,List<double>> times = new SortedDictionary<string,List<double>>();
        public void Add(string label, double value)
        {
            if (!times.ContainsKey(label)) times[label]=new List<double>();
            times[label].Add(value);
        }
        public void Duration(string label, ulong[] r, int begin, int end)
        {
            ulong a=r[3+begin], b=r[3+end];
            if(a>0 && b>=a) Add(label, 1000.0*(b-a)/r[0]);
        }
        public void Pair(ulong[] h, ulong[] p)
        {
            pairs++;
            if (h[39]!=2 || p[38]!=1) {bad++; return;}
            if (p[44]!=0) {applied++; Duration("Giriş öncesi bekleme",p,3,4);}
            if (h[53]!=0) jumps++;
            if (h[30]!=0 && h[54]==0) vrr++;
            if (h[52]>0 && h[51]>=h[52]) lagSamples++;
            Duration("Aktarım hazırlığı ve yakalama",p,0,1);
            Duration("Köprü gönderimi",p,1,2);
            Duration("Host yanıtı bekleme",p,5,6);
            Duration("Host kopyası ve sunuma giriş",h,0,10);
            Duration("D3D11 ve D3D12 aktarım çağrıları",h,10,14);
            Duration("Önceki NR işini bekleme",h,15,16);
            if (h[40]>0) Add("NR GPU zaman örneği",h[40]/1000.0);
            Duration("Gizli sunum",h,21,22);
            Duration("FG sunum çağrısı",h,23,24);
            Duration("Kopya kontrolü ve yanıt hazırlığı",h,24,1);
            Duration("Host işlem süresi",h,0,1);
        }
        public void Print(StringBuilder sb, string label)
        {
            if(pairs==0) return;
            sb.AppendLine().AppendLine(label);
            sb.AppendFormat("Eşleşen kare {0}   Başarısız {1}   Bekleme uygulanan {2}   FG uyarı koşulu {3}   VRR isteği {4}   DXGI örneği {5}\n",pairs,bad,applied,jumps,vrr,lagSamples);
            sb.AppendLine("Aşama                                    Örnek     p50 ms     p95 ms     p99 ms");
            foreach(var kv in times)
            {
                var v=kv.Value;
                v.Sort();
                int n=v.Count;
                sb.AppendFormat(CultureInfo.InvariantCulture,"{0,-39} {1,7} {2,10:F3} {3,10:F3} {4,10:F3}\n",kv.Key,n,v[(n-1)/2],v[(int)Math.Ceiling(n*.95)-1],v[(int)Math.Ceiling(n*.99)-1]);
            }
        }
    }
    public static string Run(string path)
    {
        // Bounded FIFO for orphaned observations. Removing an actual pair also
        // removes its index, so one-sided logs cannot pin the reader forever.
        var pending=new Dictionary<string,ulong[]>();
        var order=new LinkedList<string>();
        var position=new Dictionary<string,LinkedListNode<string>>();
        int retired=0;
        var groups=new Group[]{null,new Group(),null,new Group(),null,new Group()};
        ulong[] drops=new ulong[2];
        int partial=0, switched=0;
        bool first=true;
        foreach(string line in File.ReadLines(path))
        {
            if(first)
            {
                first=false;
                if(!line.StartsWith("side,hz,generation,id,t0,") || !line.EndsWith(",v19,drops")) throw new FormatException("E4 CSV bekleniyor.");
                continue;
            }
            string[] x=line.Split(',');
            if(x.Length!=57 || (x[0]!="host" && x[0]!="proxy")) {partial++;continue;}
            var r=new ulong[56];
            bool ok=true;
            for(int i=0;i<56;i++) if(!ulong.TryParse(x[i+1],out r[i])) {ok=false;break;}
            if(!ok || r[0]==0 || r[35]>=6 || groups[(int)r[35]]==null) {partial++;continue;}
            int side=x[0]=="host"?1:0;
            drops[side]=Math.Max(drops[side],r[55]);
            string key=r[1]+"."+r[2]+".";
            string mine=key+side, peer=key+(1-side);
            ulong[] other;
            if(!pending.TryGetValue(peer,out other))
            {
                if(pending.ContainsKey(mine)) {partial++;continue;}
                if(pending.Count==4096)
                {
                    string oldest=order.First.Value;
                    order.RemoveFirst();
                    position.Remove(oldest);
                    pending.Remove(oldest);
                    retired++;
                }
                pending.Add(mine,r);
                position.Add(mine,order.AddLast(mine));
                continue;
            }
            order.Remove(position[peer]);
            position.Remove(peer);
            pending.Remove(peer);
            if(other[0]!=r[0] || other[35]!=r[35]) {switched++;continue;}
            groups[(int)r[35]].Pair(side==1?r:other,side==1?other:r);
        }
        var sb=new StringBuilder();
        sb.AppendLine("Lemmylevni 2.1.2 XeFG E4 | Aşama süreleri");
        sb.AppendLine("Fiziksel giriş gecikmesi ölçülmedi. Örtüşen aşamalar toplanmaz. Eksik zamanlar hariçtir.");
        sb.AppendFormat("Eşleşmeyen {0}   Eksik veya geçersiz {1}   Mod geçişi {2}   Bildirilen kayıt kaybı {3}\n",retired+pending.Count,partial,switched,drops[0]+drops[1]);
        groups[1].Print(sb,"Yalnız kayıt");
        groups[3].Print(sb,"Uyarlamalı giriş seçili");
        groups[5].Print(sb,"VRR denemesi seçili");
        return sb.ToString();
    }
}
'@
$summary = [E4Report]::Run($Csv)
$outFile = [IO.Path]::ChangeExtension($Csv, ('ozet-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '.txt'))
$stream = [IO.File]::Open($outFile, [IO.FileMode]::CreateNew)
try {
    $data = [Text.Encoding]::UTF8.GetBytes($summary)
    $stream.Write($data,0,$data.Length)
} finally { $stream.Dispose() }
Write-Host $summary
Write-Host $outFile
