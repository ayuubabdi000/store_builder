const NAMES = ["Your business", "Your products", "How you sell", "Look and publish"];

/** Where somebody who sells already is, of four steps (012, FR-1103). */
export function OwnSteps({ now }: { now: 1 | 2 | 3 | 4 }) {
  return (
    <ol className="own-steps" aria-label="Steps">
      {NAMES.map((name, index) => (
        <li key={name} className={index + 1 < now ? "done" : undefined} aria-current={index + 1 === now ? "step" : undefined}>
          <span className="number">{index + 1}</span> <span className="name">{name}</span>
          {index + 1 < now && <span className="hidden-label"> (done)</span>}
        </li>
      ))}
    </ol>
  );
}
