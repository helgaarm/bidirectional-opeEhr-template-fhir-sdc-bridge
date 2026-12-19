using System.Diagnostics;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;

static async Task<JsonDocument> RunBridge(string operation, string path)
{
    string cp = Environment.GetEnvironmentVariable("BRIDGE_CLASSPATH") ?? throw new ArgumentException();
    using var child = Process.Start(new ProcessStartInfo("java")
    {
        UseShellExecute = false,
        RedirectStandardOutput = true,
        RedirectStandardError = true,
        ArgumentList = { "-Xmx256m", "-cp", cp, "org.openehr.bridge.Main", "sdc", operation, path, "2026-12-18" }
    }) ?? throw new InvalidOperationException();
    using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(30));
    try
    {
        // Drain diagnostics concurrently and reject a result larger than 1 MiB.
        var drain = child.StandardError.BaseStream.CopyToAsync(Stream.Null, timeout.Token);
        var bytes = new byte[1_048_577];
        var length = await child.StandardOutput.BaseStream.ReadAtLeastAsync(bytes, bytes.Length,
            throwOnEndOfStream: false, cancellationToken: timeout.Token);
        if (length == bytes.Length) throw new InvalidDataException();
        await Task.WhenAll(drain, child.WaitForExitAsync(timeout.Token));
        if (child.ExitCode != 0) throw new InvalidDataException();
        return JsonDocument.Parse(bytes.AsMemory(0, length));
    }
    finally
    {
        if (!child.HasExited) child.Kill(entireProcessTree: true);
    }
}

try
{
    if (args.Length != 2 || args[0] is not ("populate" or "observations")) throw new ArgumentException();
    string operation = args[0], target = operation == "populate" ? "QuestionnaireResponse" : "Bundle";
    using var document = await RunBridge(operation, args[1]);
    var root = document.RootElement;
    var report = root.GetProperty("report");
    var resource = root.GetProperty("resource");
    string? sdcVersion = report.GetProperty("sdcVersion").GetString();
    int traceEntries = root.GetProperty("trace").GetArrayLength();
    string? sourceSha256 = report.GetProperty("sourceSha256").GetString();
    // Hash the compact resource with the decimal precision supplied by the Java bridge.
    var targetSha256 = Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(resource.GetRawText())));
    if (report.GetProperty("status").GetString() != "review" || report.GetProperty("mode").GetString() != "synthetic-only"
        || report.GetProperty("clinicalApproval").GetBoolean() || report.GetProperty("persisted").GetBoolean()
        || report.GetProperty("operation").GetString() != operation || resource.GetProperty("resourceType").GetString() != target
        || sdcVersion is not ("3.0.0" or "4.0.0") || report.GetProperty("traceEntries").GetInt32() != traceEntries
        || sourceSha256 is not { Length: 64 } || !sourceSha256.All(char.IsAsciiHexDigitLower)
        || report.GetProperty("targetSha256").GetString() != targetSha256)
        throw new InvalidDataException();
    string? conversionWarningCode = null;
    if (operation == "populate")
    {
        conversionWarningCode = report.GetProperty("operationOutcome").GetProperty("issue")[0]
            .GetProperty("details").GetProperty("coding")[0].GetProperty("code").GetString();
        if (conversionWarningCode != "BRIDGE_CONVERSION_REVIEW") throw new InvalidDataException();
    }
    Console.WriteLine(JsonSerializer.Serialize(new
    {
        status = "review", operation, sdcVersion, target, traceEntries, sourceSha256, targetSha256, conversionWarningCode
    }, new JsonSerializerOptions { DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull }));
    return 0;
}
catch (Exception)
{
    Console.Error.WriteLine("SDC request refused.");
    return 1;
}
