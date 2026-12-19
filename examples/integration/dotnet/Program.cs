using System.Diagnostics;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;

try
{
    var classpath = Environment.GetEnvironmentVariable("BRIDGE_CLASSPATH");
    var versioned = args.Length == 4 && args[0] == "reverse-fhir";
    var reverse = versioned || (args.Length == 3 && args[0] == "reverse");
    if ((!reverse && args.Length != 1) || string.IsNullOrEmpty(classpath)) throw new ArgumentException();
    var mode = reverse ? args[^1] : "extended";
    var start = new ProcessStartInfo("java")
    {
        UseShellExecute = false,
        RedirectStandardOutput = true,
        StandardOutputEncoding = Encoding.UTF8,
        RedirectStandardError = true,
        ArgumentList = { "-Xmx256m", "-cp", classpath, "org.openehr.bridge.Main" }
    };
    foreach (var arg in reverse ? args : new[] { "convert", args[0], mode })
        start.ArgumentList.Add(arg);
    start.ArgumentList.Add("2026-12-18");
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
    var conversionWarningCode = report.GetProperty("operationOutcome").GetProperty("issue")[0]
        .GetProperty("details").GetProperty("coding")[0].GetProperty("code").GetString();
    if (mode != "extended" || status != "review" || conversionWarningCode != "BRIDGE_CONVERSION_REVIEW")
        throw new InvalidOperationException();
    var source = report.GetProperty("source");
    if (versioned && (source.GetProperty("version").GetString() != args[1] ||
        result.RootElement.GetProperty("canonical").GetProperty("sources")[0].GetProperty("version").GetString() != args[1]))
        throw new InvalidOperationException();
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
        sourceSha256 = source.GetProperty("sha256").GetString(),
        targetSha256,
        conversionWarningCode,
        fhirVersion = versioned ? args[1] : null
    }, new JsonSerializerOptions { DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull }));
    return 0;
}
catch (Exception)
{
    Console.Error.WriteLine("No draft available for review.");
    return 1;
}
