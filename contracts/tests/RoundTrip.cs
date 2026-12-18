using System;
using System.IO;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.Json.Serialization;
using OpenEhr.Bridge.Contracts;

var options = new JsonSerializerOptions { UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow };
foreach (string arg in args)
{
    Type type = Path.GetFileName(Path.GetDirectoryName(arg)) switch
    {
        "canonical" => typeof(ModelPackage),
        "registry" => typeof(MappingRegistry),
        "reports" => typeof(ConversionReport),
        "authoring" => typeof(AuthoringModel),
        "clinical-models" => typeof(ClinicalModel),
        "clinical-samples" => typeof(ClinicalSample),
        "scoped-manifests" => typeof(ScopedManifest),
        "absence-manifests" => typeof(AbsenceManifest),
        "absence-contexts" => typeof(AbsenceContext),
        "absence-execution" => typeof(AbsenceExecution),
        _ => throw new ArgumentException("Unknown fixture family")
    };
    var input = JsonNode.Parse(File.ReadAllBytes(arg));
    object? record = input.Deserialize(type, options);
    if (!JsonNode.DeepEquals(input, JsonSerializer.SerializeToNode(record, type, options)))
        throw new InvalidOperationException(".NET record changed the JSON tree for " + arg);
}
Console.WriteLine($".NET records preserved {args.Length} JSON trees.");
