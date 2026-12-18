// QSP command-line front-end implementing core/spec/cli.md (spec_version 2).
//
//   QSP.Cli <N>        // N as a decimal string argument
//   echo <N> | QSP.Cli // or on stdin when no argument is given
//   QSP.Cli --batch    // warm batch mode: one N per stdin line, one JSON line per N, one process
//   QSP.Cli --version  // runtime version, target framework, and NativeAOT marker
//
// Writes exactly one JSON line per N to stdout; diagnostics go to stderr.
// Exit codes (single-N mode): 0 factored/prime, 1 failed, 2 invalid. Batch mode exits 0.
using System.Diagnostics;
using System.Globalization;
using System.Numerics;
using System.Text.Json;
using QSP;

const int ExitOk = 0, ExitFailed = 1, ExitInvalid = 2;

// --version: the runtime actually executing this build (e.g. ".NET 11.0.1"), the TFM it was built for,
// and, for NativeAOT builds, "NativeAOT". Works on every variant (framework-dependent JIT, NativeAOT).
if (args.Length == 1 && (args[0] == "--version" || args[0] == "-V"))
{
    Console.Out.WriteLine(VersionString());
    return ExitOk;
}

if (args.Length == 1 && args[0] == "--batch")
{
    string? line;
    while ((line = Console.In.ReadLine()) is not null)
    {
        if (line.Trim().Length == 0)
            continue;
        Emit(Solve(line).payload);
    }
    return ExitOk;
}

if (args.Length > 1)
{
    Console.Error.WriteLine("usage: QSP.Cli [N | --batch | --version]   (reads N from stdin when omitted)");
    Emit(new Dictionary<string, object?> { ["n"] = string.Join(" ", args), ["status"] = "invalid", ["error"] = "expected a single argument" });
    return ExitInvalid;
}

string raw = args.Length == 1 ? args[0] : Console.In.ReadToEnd();
var (single, code) = Solve(raw);
Emit(single);
return code;

static (Dictionary<string, object?> payload, int code) Solve(string raw)
{
    string trimmed = raw.Trim();
    var stopwatch = Stopwatch.StartNew();

    if (!TryParseN(trimmed, out BigInteger n))
        return (new() { ["n"] = trimmed, ["status"] = "invalid", ["error"] = $"not a decimal integer: '{trimmed}'" }, ExitInvalid);
    if (n < 2)
        return (new() { ["n"] = trimmed, ["status"] = "invalid", ["error"] = $"N must be >= 2, got {n}" }, ExitInvalid);

    BigInteger p, q;
    var profile = new StageProfile();
    try
    {
        // Route through the narrow 64-bit factorizer whenever N fits, exactly as the
        // reference library intends; fall back to the BigInteger factorizer above that.
        if (n <= ulong.MaxValue)
        {
            var (up, uq) = new UInt64Factorizer().Factor((ulong)n, profile);
            p = up;
            q = uq;
        }
        else
        {
            (p, q) = new BigIntegerFactorizer().Factor(n, profile);
        }
    }
    catch (Exception ex)
    {
        Console.Error.WriteLine(ex);
        return (new() { ["n"] = n.ToString(CultureInfo.InvariantCulture), ["status"] = "failed", ["error"] = $"{ex.GetType().Name}: {ex.Message}" }, ExitFailed);
    }

    stopwatch.Stop();
    double elapsedMs = stopwatch.Elapsed.TotalMilliseconds;

    // The library signals "no non-trivial split" by returning (1, N) or (N, 1); that is
    // also how it reports a prime, so report it as the spec's 'prime' shape and let the
    // verifier judge it against the expected outcome.
    bool trivial = p == BigInteger.One || q == BigInteger.One || p == n || q == n;
    if (trivial)
    {
        p = BigInteger.One;
        q = n;
    }

    return (new()
    {
        ["n"] = n.ToString(CultureInfo.InvariantCulture),
        ["status"] = trivial ? "prime" : "factored",
        ["p"] = p.ToString(CultureInfo.InvariantCulture),
        ["q"] = q.ToString(CultureInfo.InvariantCulture),
        ["elapsed_ms"] = Math.Round(elapsedMs, 6),
        ["stats"] = new Dictionary<string, object?>
        {
            ["stage_ms"] = new Dictionary<string, object?>
            {
                ["guards"] = Math.Round(profile.GuardsMs, 6),
                ["factor_base"] = Math.Round(profile.FactorBaseMs, 6),
                ["sieve"] = Math.Round(profile.SieveMs, 6),
                ["gf2"] = Math.Round(profile.Gf2Ms, 6),
                ["extract"] = Math.Round(profile.ExtractMs, 6),
            },
            ["counters"] = new Dictionary<string, object?>
            {
                ["B"] = profile.B,
                ["fb_size"] = profile.FbSize,
                ["relations"] = profile.Relations,
                ["deps_tried"] = profile.DepsTried,
                ["partial_relations"] = profile.PartialRelations,
                ["combined_relations"] = profile.CombinedRelations,
                ["polys"] = profile.Polys,
            },
        },
    }, ExitOk);
}

static bool TryParseN(string text, out BigInteger value)
{
    value = BigInteger.Zero;
    if (text.Length == 0)
        return false;
    int start = text[0] == '-' ? 1 : 0;
    if (start == text.Length)
        return false;
    for (int i = start; i < text.Length; i++)
    {
        if (text[i] < '0' || text[i] > '9')
            return false;
    }
    return BigInteger.TryParse(text, NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture, out value);
}

// Written with Utf8JsonWriter instead of the reflection-based JsonSerializer.Serialize so the same source also
// runs under NativeAOT (where reflection-based JSON is disabled). Output is byte-identical to
// JsonSerializer.Serialize(Dictionary<string, object?>): same key order, default JavaScriptEncoder escaping,
// and the same number formatting.
static void Emit(Dictionary<string, object?> payload)
{
    var buffer = new System.Buffers.ArrayBufferWriter<byte>();
    using (var writer = new Utf8JsonWriter(buffer))
        WriteValue(writer, payload);
    Console.Out.WriteLine(System.Text.Encoding.UTF8.GetString(buffer.WrittenSpan));
    Console.Out.Flush();
}

static void WriteValue(Utf8JsonWriter writer, object? value)
{
    switch (value)
    {
        case null: writer.WriteNullValue(); break;
        case string s: writer.WriteStringValue(s); break;
        case double d: writer.WriteNumberValue(d); break;
        case int i: writer.WriteNumberValue(i); break;
        case long l: writer.WriteNumberValue(l); break;
        case bool b: writer.WriteBooleanValue(b); break;
        case Dictionary<string, object?> dict:
            writer.WriteStartObject();
            foreach (var (key, v) in dict)
            {
                writer.WritePropertyName(key);
                WriteValue(writer, v);
            }
            writer.WriteEndObject();
            break;
        default: throw new InvalidOperationException($"unsupported JSON value type {value.GetType()}");
    }
}

static string VersionString()
{
    string tfm = System.Reflection.CustomAttributeExtensions
        .GetCustomAttribute<System.Runtime.Versioning.TargetFrameworkAttribute>(typeof(Program).Assembly)?
        .FrameworkName ?? "";
    // ".NETCoreApp,Version=v11.0" -> "net11.0"
    int v = tfm.IndexOf("Version=v", StringComparison.Ordinal);
    string tfmShort = v >= 0 ? "net" + tfm[(v + "Version=v".Length)..] : tfm;
    bool aot = !System.Runtime.CompilerServices.RuntimeFeature.IsDynamicCodeSupported;
    string desc = System.Runtime.InteropServices.RuntimeInformation.FrameworkDescription; // ".NET 11.0.1"
    bool simd = Environment.GetEnvironmentVariable("QSP_SIMD") is "1" or "true" or "TRUE" or "yes";
    bool mt = int.TryParse(Environment.GetEnvironmentVariable("QSP_THREADS"), out int nt) && nt > 1;
    string extra = (simd ? " AVX2 SIMD" : "") + (mt ? " MT" : "");
    return $"{desc}{(tfmShort.Length > 0 ? $" ({tfmShort})" : "")}{(aot ? " NativeAOT" : "")}{extra}";
}

// Top-level statements compile into a synthesized Program class; this partial declaration names it for typeof().
partial class Program;
