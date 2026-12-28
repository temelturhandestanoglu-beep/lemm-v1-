# Build the image guard with the same D3DCompiler as the standalone WARP reference.
# Only the Windows build needs these inputs. No generated files belong beside the game.
param([Parameter(Mandatory = $true)][string]$OutputDirectory)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$source = Join-Path $PSScriptRoot '../OptiScaler/dlssnr/amd/GoruntuKoruma.h'
$text = [IO.File]::ReadAllText($source).Replace("`r`n", "`n")
$literal = [regex]::Matches($text, '(?s)inline constexpr char GoruntuKorumaShader\[\] =\s*R"\((.*?)\)";')
if ($literal.Count -ne 1) { throw 'Expected one GoruntuKorumaShader literal.' }
# Join adjacent C++ raw strings exactly as the compiler does, without a separator.
$parts = [regex]::Split($literal[0].Groups[1].Value, '\)"\s+R"\(')
foreach ($part in $parts) {
    if ([Text.Encoding]::UTF8.GetByteCount($part) -gt 16380) { throw 'MSVC shader literal too long.' }
}
# sizeof(GoruntuKorumaShader) includes the trailing zero.
$bytes = [Text.Encoding]::UTF8.GetBytes(($parts -join '') + [char]0)

Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;

public static class NrGuardCompiler
{
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Ansi)]
    struct Macro { public string Name, Value; }

    [DllImport("d3dcompiler_47.dll", ExactSpelling = true, CharSet = CharSet.Ansi)]
    static extern int D3DCompile(byte[] source, UIntPtr length, string name, [In] Macro[] defines,
        IntPtr include, string entry, string target, uint flags1, uint flags2, out IntPtr code, out IntPtr error);

    // The two ID3DBlob methods follow IUnknown in the vtable.
    delegate IntPtr BufferPointer(IntPtr self);
    delegate UIntPtr BufferSize(IntPtr self);
    static Delegate Method(IntPtr blob, int index, Type type)
    {
        var address = Marshal.ReadIntPtr(Marshal.ReadIntPtr(blob), index * IntPtr.Size);
        return Marshal.GetDelegateForFunctionPointer(address, type);
    }
    static IntPtr Pointer(IntPtr blob) { return ((BufferPointer)Method(blob, 3, typeof(BufferPointer)))(blob); }

    public static byte[] Compile(byte[] source, string entry, string name, bool scene, string profile)
    {
        return CompileWithFlags(source, entry, name, scene ? "LEMMY_SCENE_SDR" : null, profile, 0);
    }

    public static byte[] CompileWithFlags(byte[] source, string entry, string name, string define, string profile, uint flags)
    {
        var macros = new Macro[] { new Macro { Name = define, Value = "1" }, new Macro() };
        IntPtr code, error;
        int hr = D3DCompile(source, new UIntPtr((uint)source.Length), name, String.IsNullOrEmpty(define) ? null : macros,
                            IntPtr.Zero, entry, profile, flags, 0, out code, out error);
        try
        {
            if (hr < 0)
                throw new Exception(name + ": " + (error == IntPtr.Zero ? hr.ToString() : Marshal.PtrToStringAnsi(Pointer(error))));
            int size = checked((int)((BufferSize)Method(code, 4, typeof(BufferSize)))(code).ToUInt64());
            var bytes = new byte[size];
            Marshal.Copy(Pointer(code), bytes, 0, size);
            return bytes;
        }
        finally
        {
            if (error != IntPtr.Zero) Marshal.Release(error);
            if (code != IntPtr.Zero) Marshal.Release(code);
        }
    }
}
'@

$header = [Text.StringBuilder]::new()
[void]$header.AppendLine('#pragma once')
[void]$header.AppendLine('namespace LemmyGuardDxbc {')
$present = [IO.File]::ReadAllText((Join-Path $PSScriptRoot '../OptiScaler/dlssnr/amd/PresentShaders212.h')).Replace("`r`n", "`n")
$stabilizer = [IO.File]::ReadAllText((Join-Path $PSScriptRoot '../OptiScaler/dlssnr/amd/ResidualStabilizer.h')).Replace("`r`n", "`n")
$residual = [regex]::Matches($stabilizer, '(?s)inline constexpr char ResidualStabilizerShader\[\] =\s*R"\((.*?)\)";')
if ($residual.Count -ne 1) { throw 'Expected one ResidualStabilizerShader literal.' }
$toneSource = [IO.File]::ReadAllText((Join-Path $PSScriptRoot '../OptiScaler/dlssnr/amd/ToneMatch.h')).Replace("`r`n", "`n")
$tone = [regex]::Matches($toneSource, '(?s)inline constexpr char ToneMatchShader\[\] =\s*R"\((.*?)\)";')
if ($tone.Count -ne 1) { throw 'Expected one ToneMatchShader literal.' }
if ([Text.Encoding]::UTF8.GetByteCount($tone[0].Groups[1].Value) -gt 16380) { throw 'MSVC shader literal too long.' }
$tonePasses = @('Measure', 'Across', 'Down', 'Gather', 'Whole', 'Fit', 'Match')
# Entry point, source, label, D3DCompile flags and whether sizeof included the NUL.
# Foveation uses D3DCOMPILE_OPTIMIZATION_LEVEL3 (1 << 15).
$nr = [ordered]@{
    FoveationWarpColour   = @('WarpColour', 'Foveation', 'Shader', 'foveated NR', 32768, $true)
    FoveationWarpGuides   = @('WarpGuides', 'Foveation', 'Shader', 'foveated NR', 32768, $true)
    FoveationUnwarpResult = @('UnwarpResult', 'Foveation', 'Shader', 'foveated NR', 32768, $true)
    BoilPrepare           = @('Prepare', 'BoilFilter', 'BoilFilterShader', 'NR boiling filter', 0, $true)
    BoilFilter            = @('Filter', 'BoilFilter', 'BoilFilterShader', 'NR boiling filter', 0, $true)
    GhostReduce503        = @('ReduceGhost503', 'Ghost503', 'GhostShader503', 'Silver #503', 0, $false)
}
foreach ($symbol in 'LUMA','FIT','FILL','APPLY','WHOLE','LIGHT') {
    $nr['Guide' + $symbol] = @('main', 'GuideRepair', 'GuideRepairShader', 'Guide repair', 32768, $false)
}
$programs = [ordered]@{ PresentCompose='cs_5_0'; PresentDensify='cs_5_0'; PresentVS='vs_5_0'; PresentPS='ps_5_0'; PresentDepth='ps_5_0' }
foreach ($variant in (@('Surface', 'Blocks', 'Changes', 'Share', 'Apply', 'Scene', 'ResidualStabilizer') + @($tonePasses | ForEach-Object { 'Tone' + $_ }) +
                      @($programs.Keys) + @($nr.Keys))) {
    $scene = $variant -eq 'Scene'
    $entry = if ($scene) { 'Apply' } else { $variant }
    $name = switch ($variant) {
        'Surface' { 'Lemmylevni NR bright edge guard' }
        'Scene'   { 'Lemmylevni image guard: scene SDR' }
        default   { 'Lemmylevni image guard: ' + $entry.ToLowerInvariant() }
    }
    if ($variant -eq 'ResidualStabilizer') {
        # Match sizeof(ResidualStabilizerShader), including the trailing zero, and the runtime flags.
        $sourceBytes = [Text.Encoding]::UTF8.GetBytes($residual[0].Groups[1].Value + [char]0)
        $code = [NrGuardCompiler]::Compile($sourceBytes, 'main', 'AMD stabilizer', $false, 'cs_5_0')
    } elseif ($variant -clike 'Tone*') {
        $entry = $variant.Substring(4)
        $sourceBytes = [Text.Encoding]::UTF8.GetBytes($tone[0].Groups[1].Value + [char]0)
        $code = [NrGuardCompiler]::Compile($sourceBytes, $entry, 'Lemmylevni tone match: ' + $entry, $false, 'cs_5_0')
    } elseif ($nr.Contains($variant)) {
        $define = if ($variant -clike 'Guide*') { $variant.Substring(5) } else { '' }
        $entry, $fileName, $literalName, $label, $flags, $withZero = $nr[$variant]
        $path = Join-Path $PSScriptRoot "../OptiScaler/dlssnr/amd/$fileName.h"
        $body = [IO.File]::ReadAllText($path).Replace("`r`n", "`n")
        $raw = [regex]::Matches($body, ('(?s)inline constexpr char ' + $literalName + '\[\] =\s*R"\((.*?)\)";'))
        if ($raw.Count -ne 1) { throw "Missing or duplicate source: $variant" }
        $hlsl = $raw[0].Groups[1].Value
        if ($withZero) { $hlsl += [char]0 }
        $sourceBytes = [Text.Encoding]::UTF8.GetBytes($hlsl)
        $code = [NrGuardCompiler]::CompileWithFlags($sourceBytes, $entry, $label, $define, 'cs_5_0', $flags)
    } elseif ($programs.Contains($variant)) {
        $raw = [regex]::Matches($present, ('(?s)inline constexpr char ' + $variant + '\[\] =\s*R"\((.*?)\)";'))
        if ($raw.Count -ne 1) { throw "Missing or duplicate source: $variant" }
        $sourceBytes = [Text.Encoding]::UTF8.GetBytes($raw[0].Groups[1].Value)
        $code = [NrGuardCompiler]::Compile($sourceBytes, 'main', $variant, $false, $programs[$variant])
    } else {
        $code = [NrGuardCompiler]::Compile($bytes, $entry, $name, $scene, 'cs_5_0')
    }
    if ($code.Length -lt 32 -or [Text.Encoding]::ASCII.GetString($code, 0, 4) -cne 'DXBC') {
        throw "Invalid shader $variant"
    }
    [void]$header.AppendLine("inline constexpr unsigned char $variant[] = {")
    for ($i = 0; $i -lt $code.Length; $i += 32) {
        $end = [Math]::Min($i + 31, $code.Length - 1)
        [void]$header.AppendLine(($code[$i..$end] -join ',') + ',')
    }
    [void]$header.AppendLine('};')
    Write-Host "NR guard $variant $($code.Length) bytes"
}
[void]$header.AppendLine('}')
$dir = [IO.Directory]::CreateDirectory([IO.Path]::GetFullPath($OutputDirectory))
$file = Join-Path $dir.FullName 'LemmyGuardDxbc.h'
if (!(Test-Path -LiteralPath $file) -or [IO.File]::ReadAllText($file) -cne $header.ToString()) {
    [IO.File]::WriteAllText($file, $header.ToString(), [Text.Encoding]::ASCII)
}
