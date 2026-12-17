using System.Net.Http.Json;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace RagApi;

/// <summary>The 'G' in RAG: answer a question from the retrieved chunks only. Modes: extractive (no LLM) or ollama.</summary>
public sealed class Generator
{
    private const string SystemPrompt =
        "You answer questions using ONLY the numbered context passages. Cite passages like [1]. " +
        "If the context does not contain the answer, say you don't know. Be concise.";

    private readonly HttpClient _ollama;
    private readonly string _chatModel;
    public string Mode { get; }

    public Generator(string mode, HttpClient ollama, string chatModel)
        => (Mode, _ollama, _chatModel) = (mode, ollama, chatModel);

    public async Task<(string Answer, string Mode)> AnswerAsync(string question, IReadOnlyList<Hit> hits)
    {
        if (hits.Count == 0) return ("I don't have information about that in the ingested documents.", "no-context");

        if (Mode == "ollama")
        {
            var ctx = new StringBuilder();
            for (int i = 0; i < hits.Count; i++)
                ctx.Append($"[{i + 1}] ({hits[i].Filename} > {(hits[i].Heading.Length > 0 ? hits[i].Heading : "intro")})\n{hits[i].Text}\n\n");
            var prompt = $"<context>\n{ctx.ToString().TrimEnd()}\n</context>\n\nQuestion: {question}";
            try
            {
                var resp = await _ollama.PostAsJsonAsync("/api/chat", new
                {
                    model = _chatModel,
                    stream = false,
                    messages = new[] { new { role = "system", content = SystemPrompt }, new { role = "user", content = prompt } }
                });
                resp.EnsureSuccessStatusCode();
                using var doc = JsonDocument.Parse(await resp.Content.ReadAsStringAsync());
                return (doc.RootElement.GetProperty("message").GetProperty("content").GetString() ?? "", $"ollama:{_chatModel}");
            }
            catch (HttpRequestException ex)
            {
                throw new InvalidOperationException($"LLM call failed: {ex.Message}", ex);
            }
        }
        return (Extractive(question, hits[0]), "extractive");
    }

    /// <summary>No-LLM fallback: keep the sentences of the best chunk that overlap most with the question.</summary>
    private static string Extractive(string question, Hit hit)
    {
        var q = HashEmbedder.Tokenize(question).ToHashSet();
        var sents = Regex.Split(hit.Text, @"(?<=[.!?])\s+|\n+").Select(x => x.Trim()).Where(x => x.Length > 0).ToArray();   // sentences, or lines (PDF titles)
        var scored = sents.Select(s => HashEmbedder.Tokenize(s).Distinct().Count(q.Contains)).ToArray();
        var best = scored.Max();
        var keep = sents.Where((s, i) => scored[i] >= Math.Max(1, 0.7 * best));
        return string.Join(" ", keep) + " [1]";
    }
}
