import Head from "next/head";
export default function Missing() {
  return (
    <main className="missing">
      <Head>
        <title>Page missing | NEXUS Observatory</title>
        <meta name="robots" content="noindex,nofollow" />
        <link rel="icon" href="/nexus.svg" />
      </Head>
      <h1>NEXUS · 404</h1>
      <p>This page is outside the observatory.</p>
      <a className="btn" href="/dashboard#Overview">
        Return to Overview
      </a>
    </main>
  );
}
