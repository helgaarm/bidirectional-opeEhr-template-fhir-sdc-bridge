using System.Diagnostics;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

try
{
    var classpath = Environment.GetEnvironmentVariable("BRIDGE_CLASSPATH");
    var reverse = args.Length == 3 && args[0] == "reverse";
    if ((!reverse && args.Length != 1) || string.IsNullOrEmpty(classpath)) throw new ArgumentException();
    var path = reverse ? args[1] : args[0];
    var mode = reverse ? args[2] : "extended";
    var start = new ProcessStartInfo("java")
    {
        UseShellExecute = false,
        RedirectStandardOutput = true,
        StandardOutputEncoding = Encoding.UTF8,
        RedirectStandardError = true,
        ArgumentList = {
            "-Xmx256m", "-cp", classpath, "org.openehr.bridge.Main",
            reverse ? "reverse" : "convert", path, mode, "2026-12-18"
        }
    };
    using var process = Process.Start(start) ?? throw new InvalidOperationException();
    // Drain both pipes concurrently. Never log the source, the envelope or child diagnostics.
    var output = process.StandardOutput.ReadToEndAsync();
    var errors = process.StandardError.ReadToEndAsync();
    if (!process.WaitForExit(30_000))
    {
        process.Kill(entireProcessTree: true);
        throw new TimeoutException();
    }
    await errors;
    if (process.ExitCode != 0) throw new InvalidOperationException();
    using var result = JsonDocument.Parse(await output);
    var report = result.RootElement.GetProperty("report");
    var status = report.GetProperty("status").GetString();
    if (mode != "extended" || status != "review") throw new InvalidOperationException();
    var target = reverse ? result.RootElement.GetProperty("opt") : report.GetProperty("target");
    var targetSha256 = target.GetProperty("sha256").GetString();
    if (reverse)
    {
        var xml = target.GetProperty("xml").GetString() ?? throw new InvalidOperationException();
        var digest = Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(xml)));
        if (target.GetProperty("status").GetString() != "draft" || digest != targetSha256)
            throw new InvalidOperationException();
    }
    var counts = report.GetProperty("coverage").GetProperty("structural");
    Console.WriteLine(JsonSerializer.Serialize(new
    {
        status,
        projected = counts.GetProperty("projected").GetInt32(),
        total = counts.GetProperty("total").GetInt32(),
        sourceSha256 = report.GetProperty("source").GetProperty("sha256").GetString(),
        targetSha256
    }));
    return 0;
}
catch (Exception)
{
    Console.Error.WriteLine("No draft available for review.");
    return 1;
}
