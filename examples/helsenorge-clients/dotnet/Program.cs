using System.Diagnostics;

// Use only with a trusted local bridge installation and synthetic example files.
try
{
    if (args.Length != 2) throw new ArgumentException();
    var options = new ProcessStartInfo("python3")
    {
        UseShellExecute = false, RedirectStandardOutput = true, RedirectStandardError = true,
        ArgumentList = { "-IB", "scripts/helsenorge.py", "response", Path.GetFullPath(args[0]),
            "--response", Path.GetFullPath(args[1]), "--mode", "extended", "--release", "4.0.1",
            "--date", "2026-12-18" }
    };
    using var process = Process.Start(options)!;
    using var bytes = new MemoryStream();
    using var limit = new CancellationTokenSource(TimeSpan.FromSeconds(100));
    try
    {
        await Task.WhenAll(process.StandardOutput.BaseStream.CopyToAsync(bytes, limit.Token),
            process.StandardError.BaseStream.CopyToAsync(Stream.Null, limit.Token), process.WaitForExitAsync(limit.Token));
    }
    catch
    {
        if (!process.HasExited) process.Kill(true);
        throw;
    }
    if (process.ExitCode != 0 || bytes.Length is 0 or > 1048576) throw new InvalidDataException();
    bytes.WriteTo(Console.OpenStandardOutput());
    return 0;
}
catch (Exception)
{
    Console.Error.WriteLine("Pair refused.");
    return 1;
}
