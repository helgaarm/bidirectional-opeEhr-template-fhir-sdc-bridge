using System.Diagnostics;
using System.Text.Json;

static string Digest(JsonElement node, string key)
{
    string? value = node.GetProperty(key).GetString();
    if (value is not { Length: 64 } || !value.All(char.IsAsciiHexDigitLower)) throw new InvalidDataException();
    return value;
}

static async Task<JsonDocument> Discover(string[] paths)
{
    string cp = Environment.GetEnvironmentVariable("BRIDGE_CLASSPATH") ?? throw new ArgumentException();
    if (cp.Length == 0 || paths.Length is < 4 or > 11) throw new ArgumentException();
    var start = new ProcessStartInfo("java")
    {
        UseShellExecute = false,
        RedirectStandardOutput = true,
        RedirectStandardError = true,
        ArgumentList = { "-Xmx256m", "-cp", cp, "org.openehr.bridge.Main", "semantic-discover" }
    };
    foreach (string path in paths) start.ArgumentList.Add(path);
    using var child = Process.Start(start) ?? throw new InvalidOperationException();
    using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(30));
    try
    {
        // Drain diagnostics concurrently and reject output larger than 1 MiB.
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
    using var document = await Discover(args);
    var result = document.RootElement;
    string? status = result.GetProperty("status").GetString();
    string discoveryId = Digest(result, "discoveryId");
    var candidates = result.GetProperty("candidates");
    if (result.GetProperty("schemaVersion").GetString() != "0.1.0" || result.GetProperty("scope").GetString() != "review-only"
        || status is not ("proposed" or "unresolved" or "ambiguous") || result.GetProperty("clinicalApproval").GetBoolean())
        throw new InvalidDataException();
    var ids = new HashSet<string>();
    var questions = new HashSet<string>();
    int eligible = 0;
    foreach (var candidate in candidates.EnumerateArray())
    {
        string question = Digest(candidate, "questionId");
        if (!ids.Add(Digest(candidate, "candidateId"))) throw new InvalidDataException();
        if (candidate.GetProperty("eligible").GetBoolean())
        {
            eligible++;
            questions.Add(question);
        }
    }
    Console.WriteLine(JsonSerializer.Serialize(new
    {
        status, discoveryId, candidates = candidates.GetArrayLength(), eligible,
        eligibleQuestions = questions.Count, clinicalApproval = false
    }));
    return 0;
}
catch (Exception)
{
    Console.Error.WriteLine("Semantic discovery refused.");
    return 1;
}
