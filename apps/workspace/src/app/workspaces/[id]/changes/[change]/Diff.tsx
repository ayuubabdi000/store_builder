/** The exact changes, one part for each file. React shows them as text, never as a page. */

type File = { name: string; isNew: boolean; lines: string[] };

const KINDS: Record<string, string> = { "+": "added", "-": "removed", "@": "place" };

function split(diff: string): File[] {
  return diff
    .split(/^diff --git /m)
    .slice(1)
    .map((part) => {
      const lines = part.trimEnd().split("\n");
      const first = lines[0] ?? "";
      const start = lines.findIndex((line) => line.startsWith("@@"));
      return {
        name: first.slice(first.lastIndexOf(" b/") + 3),
        isNew: lines.some((line, index) => index < start && line.startsWith("new file")),
        lines: start < 0 ? [] : lines.slice(start),
      };
    });
}

const count = (file: File, sign: string) => file.lines.filter((line) => line[0] === sign).length;

export function Diff({ diff }: { diff: string }) {
  const files = split(diff);
  return (
    <section className="card" aria-labelledby="exact">
      <h2 id="exact">The exact changes</h2>
      <p className="hint">
        {files.length === 1 ? "1 file" : `${files.length} files`}. Lines with + are new, and lines with − are gone.
      </p>
      {files.map((file) => (
        <details key={file.name} className="diff">
          <summary>
            <span className="address">{file.name}</span>{" "}
            <span className="hint">
              {file.isNew ? "new file, " : ""}
              {count(file, "+")} added, {count(file, "-")} removed
            </span>
          </summary>
          <pre tabIndex={0} aria-label={`Changes in ${file.name}`}>
            {file.lines.map((line, index) => (
              <span key={index} className={KINDS[line.charAt(0)]}>
                {line[0] === "-" ? `−${line.slice(1)}` : line}
                {"\n"}
              </span>
            ))}
          </pre>
        </details>
      ))}
    </section>
  );
}
