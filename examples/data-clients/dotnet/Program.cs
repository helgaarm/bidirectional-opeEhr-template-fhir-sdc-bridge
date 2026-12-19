using System.Diagnostics;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

static async Task<JsonDocument> ConvertData(string[] args)
{
    string? cp = Environment.GetEnvironmentVariable("BRIDGE_CLASSPATH");
    if (string.IsNullOrEmpty(cp) || args.Length != 6 || args[0] is not ("response" or "composition"))
        throw new ArgumentException();
    var start = new ProcessStartInfo("java")
    {
        UseShellExecute = false,
        RedirectStandardOutput = true,
        RedirectStandardError = true,
        ArgumentList = { "-Xmx256m", "-cp", cp, "org.openehr.bridge.Main", "clinical-data",
            args[0], args[1], args[2], args[3], args[4], "2026-12-18", args[5] }
    };
    using var child = Process.Start(start) ?? throw new InvalidOperationException();
    using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(30));
    try
    {
        // Drain both pipes concurrently. The bridge limits the envelope to 1 MiB.
        var errors = child.StandardError.BaseStream.CopyToAsync(Stream.Null, timeout.Token);
        byte[] buffer = new byte[1_048_577];
        int length = await child.StandardOutput.BaseStream.ReadAtLeastAsync(
            buffer, buffer.Length, throwOnEndOfStream: false, cancellationToken: timeout.Token);
        if (length == buffer.Length) throw new InvalidDataException();
        await child.WaitForExitAsync(timeout.Token);
        await errors;
        if (child.ExitCode != 0) throw new InvalidDataException();
        return JsonDocument.Parse(buffer.AsMemory(0, length));
    }
    finally
    {
        if (!child.HasExited) child.Kill(entireProcessTree: true);
    }
}

try
{
    using var result = await ConvertData(args);
    var report = result.RootElement.GetProperty("report");
    var conversionWarningCode = report.GetProperty("operationOutcome").GetProperty("issue")[0]
        .GetProperty("details").GetProperty("coding")[0].GetProperty("code").GetString();
    var source = report.GetProperty("source");
    var sourceSha256 = source.GetProperty("sha256").GetString();
    // GetRawText preserves the original JSON decimal tokens and compact byte representation.
    var raw = result.RootElement.GetProperty("resource").GetRawText();
    var targetSha256 = Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(raw)));
    if (report.GetProperty("status").GetString() != "review" ||
        conversionWarningCode != "BRIDGE_CONVERSION_REVIEW" ||
        report.GetProperty("mode").GetString() != "synthetic-only" || report.GetProperty("clinicalApproval").GetBoolean() ||
        report.GetProperty("validation").GetProperty("answerReadback").GetString() != "matched" ||
        source.GetProperty("format").GetString() != args[0] ||
        sourceSha256 is not { Length: 64 } || !sourceSha256.All(char.IsAsciiHexDigitLower) ||
        targetSha256 != report.GetProperty("target").GetProperty("sha256").GetString())
        throw new InvalidDataException();
    var counts = report.GetProperty("coverage");
    Console.WriteLine(JsonSerializer.Serialize(new
    {
        status = "review", from = args[0],
        answers = counts.GetProperty("answers").GetInt32(),
        groups = counts.GetProperty("groups").GetInt32(),
        missingOptional = counts.GetProperty("missingOptional").GetInt32(),
        sourceSha256, targetSha256, conversionWarningCode
    }));
    return 0;
}
catch (Exception)
{
    Console.Error.WriteLine("Data conversion refused.");
    return 1;
}
