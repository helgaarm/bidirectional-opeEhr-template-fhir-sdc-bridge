using System.Text.Json;

internal static class BridgeNotice
{
    internal static JsonDocumentOptions JsonOptions => new() { AllowDuplicateProperties = false };

    private static readonly JsonElement Expected = LoadContract();

    private static JsonElement LoadContract()
    {
        using var stream = typeof(BridgeNotice).Assembly.GetManifestResourceStream("conversion-warning.json")
            ?? throw new InvalidDataException();
        using var document = JsonDocument.Parse(stream, JsonOptions);
        return document.RootElement.Clone();
    }

    internal static string RequireCode(JsonElement outcome)
    {
        try
        {
            // Compare every value and array length independently of JSON object key order.
            if (outcome.ValueKind != JsonValueKind.Object || !JsonElement.DeepEquals(Expected, outcome))
                throw new InvalidDataException();
        }
        catch (InvalidOperationException)
        {
            // A malformed surrogate escape can fail only when the string is compared.
            throw new InvalidDataException();
        }
        return Expected.GetProperty("issue")[0].GetProperty("details").GetProperty("coding")[0]
            .GetProperty("code").GetString() ?? throw new InvalidDataException();
    }
}
