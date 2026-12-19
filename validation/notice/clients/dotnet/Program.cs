using System.Text.Json;

public static class Program
{
    public static int Main()
    {
        try
        {
            var bytes = new byte[8193];
            int length = Console.OpenStandardInput().ReadAtLeast(bytes, bytes.Length, throwOnEndOfStream: false);
            if (length == bytes.Length) return 1;
            var report = JsonElement.Parse(bytes.AsSpan(0, length), BridgeNotice.JsonOptions);
            if (report.ValueKind != JsonValueKind.Object || report.EnumerateObject().Count() != 1) return 1;
            var code = BridgeNotice.RequireCode(report.GetProperty("operationOutcome"));
            Console.Write(code + "\n");
            return 0;
        }
        catch (Exception)
        {
            return 1;
        }
    }
}
