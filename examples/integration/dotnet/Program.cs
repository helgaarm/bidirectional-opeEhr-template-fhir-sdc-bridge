using System.Diagnostics;
using System.Text.Json;

try
{
    var classpath = Environment.GetEnvironmentVariable("BRIDGE_CLASSPATH");
    if (args.Length != 1 || string.IsNullOrEmpty(classpath)) throw new ArgumentException();
    var start = new ProcessStartInfo("java")
    {
        UseShellExecute = false,
        RedirectStandardOutput = true,
        RedirectStandardError = true,
        ArgumentList = {
            "-Xmx256m", "-cp", classpath, "org.openehr.bridge.Main",
            "convert", args[0], "extended", "2026-12-18"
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
    if (status != "review") throw new InvalidOperationException();
    var counts = report.GetProperty("coverage").GetProperty("structural");
    Console.WriteLine(JsonSerializer.Serialize(new
    {
        status,
        projected = counts.GetProperty("projected").GetInt32(),
        total = counts.GetProperty("total").GetInt32(),
        sourceSha256 = report.GetProperty("source").GetProperty("sha256").GetString(),
        targetSha256 = report.GetProperty("target").GetProperty("sha256").GetString()
    }));
    return 0;
}
catch (Exception)
{
    Console.Error.WriteLine("No draft available for review.");
    return 1;
}
