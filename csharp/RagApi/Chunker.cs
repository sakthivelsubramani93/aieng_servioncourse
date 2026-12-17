using System.Text.RegularExpressions;

namespace RagApi;

/// <summary>
/// Step 2 of ingestion: split text into chunks. Same strategy as the Python version:
/// 1) split by markdown headings, 2) pack whole paragraphs up to `size` chars (long ones split by sentence),
/// 3) carry the last ~`overlap` chars of each chunk into the next so boundary facts stay intact.
/// </summary>
public static class Chunker
{
    private static readonly Regex HeadingRx = new(@"^\s{0,3}(#{1,6})\s+(.*\S)\s*$");
    private const int MinChunkChars = 15;

    public static List<Chunk> ChunkText(string text, int size = 800, int overlap = 100)
    {
        var chunks = new List<Chunk>();
        foreach (var (heading, body) in SplitSections(text))
            foreach (var piece in Pack(body, size, overlap))
                if (piece.Trim().Length >= MinChunkChars)
                    chunks.Add(new Chunk(chunks.Count, heading, piece.Trim()));
        return chunks;
    }

    private static List<(string Heading, string Body)> SplitSections(string text)
    {
        var sections = new List<(string, string)>();
        var heading = "";
        var buf = new List<string>();
        foreach (var line in text.Split('\n'))
        {
            var m = HeadingRx.Match(line);
            if (m.Success)
            {
                if (string.Concat(buf).Trim().Length > 0) sections.Add((heading, string.Join("\n", buf)));
                heading = m.Groups[2].Value.Trim();
                buf = new List<string>();
            }
            else buf.Add(line);
        }
        if (string.Concat(buf).Trim().Length > 0) sections.Add((heading, string.Join("\n", buf)));
        return sections;
    }

    private static List<string> SplitLong(string paragraph, int size)
    {
        var result = new List<string>();
        var cur = "";
        foreach (var sent in Regex.Split(paragraph, @"(?<=[.!?])\s+"))
        {
            if (sent.Length > size)                                   // one huge sentence: split on words
            {
                if (cur.Length > 0) { result.Add(cur); cur = ""; }
                var w = "";
                foreach (var word in sent.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries))
                {
                    if (w.Length > 0 && w.Length + 1 + word.Length > size) { result.Add(w); w = word; }
                    else w = w.Length > 0 ? w + " " + word : word;
                }
                cur = w;
            }
            else if (cur.Length > 0 && cur.Length + 1 + sent.Length > size) { result.Add(cur); cur = sent; }
            else cur = cur.Length > 0 ? cur + " " + sent : sent;
        }
        if (cur.Length > 0) result.Add(cur);
        return result;
    }

    private static string OverlapTail(string text, int overlap)
    {
        if (overlap <= 0) return "";
        if (text.Length <= overlap) return text;
        var tail = text[^overlap..];
        var i = tail.IndexOf(' ');
        return i != -1 ? tail[(i + 1)..] : tail;                     // start on a word boundary
    }

    private static List<string> Pack(string body, int size, int overlap)
    {
        var units = new List<string>();
        foreach (var raw in Regex.Split(body, @"\n\s*\n"))
        {
            var p = raw.Trim();
            if (p.Length == 0) continue;
            if (p.Length <= size) units.Add(p); else units.AddRange(SplitLong(p, size));
        }

        var chunks = new List<string>();
        var cur = "";
        foreach (var u in units)
        {
            if (cur.Length > 0 && cur.Length + 2 + u.Length > size)
            {
                chunks.Add(cur);
                var tail = OverlapTail(cur, overlap);
                cur = tail.Length > 0 ? tail + " " + u : u;
            }
            else cur = cur.Length > 0 ? cur + "\n\n" + u : u;
        }
        if (cur.Length > 0) chunks.Add(cur);
        return chunks;
    }
}
