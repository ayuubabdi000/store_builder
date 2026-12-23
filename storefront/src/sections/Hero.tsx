import styles from "@/styles/hero.module.css";

export function Hero({ headline, tagline }: { headline: string; tagline: string }) {
  return (
    <section className={styles.hero}>
      <h1>{headline}</h1>
      <p>{tagline}</p>
    </section>
  );
}
