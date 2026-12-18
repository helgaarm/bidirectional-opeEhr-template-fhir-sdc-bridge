using System;
using System.Globalization;

Console.WriteLine(".NET " + Environment.Version.Major);
foreach (string tag in new[] { "nb-NO", "en-US", "invariant" })
{
    var culture = tag == "invariant" ? CultureInfo.InvariantCulture : CultureInfo.GetCultureInfo(tag);
    foreach (bool groups in new[] { true, false })
    {
        var style = groups ? NumberStyles.Number : NumberStyles.Number & ~NumberStyles.AllowThousands;
        Console.Write(tag + (groups ? " on" : " off"));
        foreach (string token in args)
        {
            bool ok = decimal.TryParse(token, style, culture, out var value);
            Console.Write(" " + (ok ? value.ToString(CultureInfo.InvariantCulture) : "-"));
        }
        Console.WriteLine();
    }
}
