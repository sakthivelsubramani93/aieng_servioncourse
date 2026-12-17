using System.Text;
using System.Text.RegularExpressions;
using UglyToad.PdfPig;
using UglyToad.PdfPig.DocumentLayoutAnalysis.TextExtractor;

namespace RagApi;

/// <summary>Step 1 of ingestion: turn an uploaded file into clean plain text. (.txt .md .csv .pdf; .docx is Python-only.)</summary>
public static class DocumentLoader
{
    private static readonly HashSet<string> Supported = new(StringComparer.OrdinalIgnoreCase)
        { ".txt", ".md", ".markdown", ".csv", ".pdf" };

    public static string Load(string filename, byte[] data)
    {
        var ext = Path.GetExtension(filename).ToLowerInvariant();
        if (!Supported.Contains(ext))
            throw new NotSupportedException($"Unsupported file type '{ext}'. Supported: {string.Join(", ", Supported.Order())}");

        string text;
        if (ext == ".pdf")
        {
            using var pdf = PdfDocument.Open(data);
            text = string.Join("\n\n", pdf.GetPages().Select(p => ContentOrderTextExtractor.GetText(p)));
        }
        else text = Encoding.UTF8.GetString(data);
        return Clean(text);
    }

    public static string Clean(string text)
    {
        text = text.Replace("\0", "").Replace("\r\n", "\n").Replace("\r", "\n");
        text = Regex.Replace(text, @"(\w)-\n(\w)", "$1$2");     // re-join words hyphenated across PDF line breaks
        text = Regex.Replace(text, @"[ \t]+", " ");              // collapse runs of spaces/tabs
        text = Regex.Replace(text, @" *\n *", "\n");
        text = Regex.Replace(text, @"\n{3,}", "\n\n");           // at most one blank line in a row
        return text.Trim();
    }
}
