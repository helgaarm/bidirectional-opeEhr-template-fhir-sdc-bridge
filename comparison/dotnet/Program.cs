using System.Diagnostics;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Text.RegularExpressions;
using System.Xml;
using DotnetOpenEhr.Archetypes.Aom2.Constraint;
using DotnetOpenEhr.Foundation;
using DotnetOpenEhr.Templates;

if (args.Length != 2)
{
    Console.Error.WriteLine("Usage: BridgeComparison <manifest.json> <cases-directory>");
    return 2;
}

// Read only pinned fixtures. None of the manifest oracle fields are consulted.
var manifestBytes = File.ReadAllBytes(args[0]);
using var manifest = JsonDocument.Parse(manifestBytes);
if (manifest.RootElement.GetProperty("schemaVersion").GetInt32() != 1)
    throw new InvalidDataException("Unsupported fixture manifest version");
var ids = new SortedDictionary<string, string>(StringComparer.Ordinal);
foreach (var entry in manifest.RootElement.GetProperty("cases").EnumerateArray())
{
    var id = entry.GetProperty("id").GetString()!;
    if (!Regex.IsMatch(id, @"\A[a-z0-9-]{1,64}\z") ||
        entry.GetProperty("file").GetString() != id + ".opt")
        throw new InvalidDataException("Invalid fixture identifier");
    ids.Add(id, entry.GetProperty("sha256").GetString()!);
}
var files = Directory.EnumerateFiles(args[1], "*.opt").Select(Path.GetFileNameWithoutExtension);
if (ids.Count == 0 || !ids.Keys.SequenceEqual(files.Order(StringComparer.Ordinal)))
    throw new InvalidDataException("Fixture inventory differs from manifest");

var cases = new List<object>();
foreach (var (id, expectedDigest) in ids)
{
    var file = new FileInfo(Path.Combine(args[1], id + ".opt"));
    if (file.LinkTarget != null || file.Length > 1_048_576)
        throw new InvalidDataException($"Invalid file or size for {id}");
    var bytes = File.ReadAllBytes(file.FullName);
    var digest = Digest(bytes);
    if (digest != expectedDigest) throw new InvalidDataException($"Digest mismatch for {id}");
    cases.Add(Probe(id, digest, bytes));
}

using var deps = JsonDocument.Parse(File.ReadAllBytes(
    Path.Combine(AppContext.BaseDirectory, "BridgeComparison.deps.json")));
var packages = deps.RootElement.GetProperty("libraries").EnumerateObject()
    .Where(p => p.Name.StartsWith("DotnetOpenEhr.", StringComparison.Ordinal))
    .OrderBy(p => p.Name, StringComparer.Ordinal)
    .Select(p => p.Name.Split('/'))
    .Select(p => new { name = p[0], version = p[1],
        license = p[0] == "DotnetOpenEhr.Bmm.Rm" ? "MIT AND Apache-2.0" : "MIT" }).ToArray();
using var process = Process.GetCurrentProcess();
var result = new
{
    runner = "dotnet",
    version = packages.Single(p => p.name == "DotnetOpenEhr.Templates").version,
    sourceRevision = "ebd243ccbd0e7a4bdde12c522d1e1ee4377e3b0b",
    runtime = $".NET {Environment.Version}",
    fixtureManifestSha256 = Digest(manifestBytes),
    cases,
    dependencies = packages,
    peakWorkingSetBytes = process.PeakWorkingSet64
};
Console.WriteLine(JsonSerializer.Serialize(result, new JsonSerializerOptions
{
    WriteIndented = true, DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull
}));
return 0;

static string Digest(byte[] bytes) => Convert.ToHexStringLower(SHA256.HashData(bytes));

static object Probe(string id, string inputSha256, byte[] bytes)
{
    // Deliberately narrow UTF-8-only guard. The native reader also prohibits DTDs.
    var xml = new UTF8Encoding(false, true).GetString(bytes);
    var blocked = xml.Contains("<!DOCTYPE", StringComparison.OrdinalIgnoreCase) || xml.Contains('\0');
    var guard = new { status = blocked ? "rejected" : "accepted",
        reason = blocked ? "doctype-or-nul" : null };
    var diagnostics = new List<string>();
    var limitations = new List<string>();
    var status = "not-run";
    var nodes = new List<object>();
    string? templateId = null, rootRmType = null;
    var timer = new Stopwatch();

    if (!blocked)
    {
        using var stream = new MemoryStream(bytes, writable: false);
        OperationalTemplate? opt = null;
        timer.Start();
        try
        {
            opt = Opt14XmlParser.Load(stream, new ParseOptions { Lenient = false });
            status = "accepted";
        }
        catch (Opt14ParseException ex)
        {
            status = "rejected";
            diagnostics.Add($"Opt14ParseException:{ex.LineNumber}:{ex.LinePosition}");
        }
        catch (XmlException ex)
        {
            status = "rejected";
            diagnostics.Add($"XmlException:{ex.LineNumber}:{ex.LinePosition}");
        }
        catch (Exception ex)
        {
            status = "error";
            diagnostics.Add(ex.GetType().Name);
        }
        timer.Stop();
        if (opt != null)
        {
            // TemplateId is a FLAT-friendly concept id. This header is the OPT id.
            templateId = opt.HeaderMetadata.GetValueOrDefault("template_id");
            rootRmType = opt.Definition.RmTypeName;
            if (string.IsNullOrWhiteSpace(templateId)) limitations.Add("native-accepted-without-template-id");
            var emptyAssertions = Walk(opt.Definition, "", nodes);
            if (emptyAssertions > 0) limitations.Add($"empty-slot-assertion-text:{emptyAssertions}");
        }
    }

    return new { id, inputSha256, native = new { status, diagnostics }, guard,
        observed = new { templateId, rootRmType, nodes },
        elapsedMs = Math.Round(timer.Elapsed.TotalMilliseconds, 3), limitations };
}

// The shared oracle addresses just these single-branch paths. Traverse the
// actual AOM graph so object occurrences remain distinct from attribute bounds.
static int Walk(CObject node, string path, List<object> nodes, CAttribute? parentAttribute = null)
{
    if (path is "/content" or "/content/data/events" or "/content/data/events/data/items"
        or "/content/data/events/data/items/value" or "/content/data/events/data/items/value/defining_code")
    {
        var occ = node.Occurrences;
        var code = node as CCodePhrase;
        nodes.Add(new
        {
            path, rmType = node.RmTypeName, nodeId = node.NodeId,
            min = occ is { HasLower: true } ? occ.Lower : (int?)null,
            max = occ == null ? (int?)null : occ.HasUpper ? occ.Upper : -1,
            existence = Bounds(parentAttribute?.Existence),
            cardinality = Bounds((parentAttribute as CMultipleAttribute)?.Cardinality?.Interval),
            units = (node as CDvQuantity)?.Items.Select(Unit).ToArray(),
            codes = code?.CodeList, terminologyId = code?.TerminologyId
        });
    }
    var emptyAssertions = node is ArchetypeSlot slot
        ? slot.Includes.Concat(slot.Excludes).Count(a => string.IsNullOrWhiteSpace(a.RawText))
        : 0;
    if (node is CComplexObject parent)
        foreach (var attr in parent.Attributes)
            foreach (var child in attr.Children)
                emptyAssertions += Walk(child, path + "/" + attr.RmAttributeName, nodes, attr);
    return emptyAssertions;
}

static object? Bounds(Interval<int>? interval) => interval == null ? null : new
{
    min = interval.HasLower ? interval.Lower : (int?)null,
    max = interval.HasUpper ? interval.Upper : -1
};

static object Unit(CQuantityItem item)
{
    var m = item.Magnitude;
    var p = item.Precision;
    return new
    {
        unit = item.Units,
        min = m is { HasLower: true } ? m.Lower : (double?)null,
        max = m is { HasUpper: true } ? m.Upper : (double?)null,
        minInclusive = m?.LowerIncluded, maxInclusive = m?.UpperIncluded,
        precision = p is { LowerIncluded: true, UpperIncluded: true } && p.Lower == p.Upper
            ? p.Lower : (int?)null
    };
}
