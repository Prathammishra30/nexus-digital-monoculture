import Head from "next/head";
import type { GetStaticPaths, GetStaticProps } from "next";

const policies: Record<string, [string, ...[string, string][]]> = {
  "privacy-policy": [
    "Privacy Policy",
    [
      "Purpose and information",
      "NEXUS for Co-operative Banks models fictional dependency failures. Only use synthetic data. Local uploads can include institution, service, vendor, category, criticality, region and upstream vendor. Questions and scenario choices support investigations, simulations and reports. Keep personal, financial and confidential information out of the workspace. Where accounts are enabled, your sign-in contact and code are processed by the API and Supabase Auth. Email and SMS delivery partners receive delivery details. Supabase keeps your login identity. NEXUS retains a pseudonymous account reference, session records and short-lived abuse limits. Contact the operator to request deletion. Local test mode uses fictional contacts and a local test inbox only.",
    ],
    [
      "Automatic processing",
      "The server receives network information including client address and uses random session credentials, request metadata and execution evidence for access control, limits and diagnostics. Application request logs omit bodies and credentials. Hosting and proxy logging need separate review.",
    ],
    [
      "Storage and deletion",
      "The browser keeps demo workspace data in memory. Local SQLite can retain synthetic session digests and results in plaintext. Uploaded registers stay in server memory. Demo sessions expire after 15 minutes and are pruned periodically during operation and at startup. End session requests deletion of current access and comparison records. Refresh alone does not revoke access. Where an operator explicitly enables institutional OIDC mode, a separate tenant-scoped store supports configurable retention, JSON data export, and cascading tenant deletion. Remove downloads separately. Production log and backup retention await formal approval.",
    ],
    [
      "AI, processors and sharing",
      "The public demo uses offline planning. In a local demo with cloud AI enabled, Google Gemini or Anthropic Claude may receive your question and limited workspace context such as the page and recent actions. Keep personal information and credentials out of questions. Registers are not sent automatically. Processing locations, international transfers, provider retention and hosting arrangements need review before external use. No analytics or tracking cookies are enabled.",
    ],
    [
      "Rights and safeguards",
      "Session checks, input limits and output escaping reduce exposure. Export the modeled graph in Data Sources. Correct fictional files locally and reload. For access, correction, deletion, withdrawal of applicable consent or grievances, contact the organizer who supplied access. Operator identity, a verified contact channel, legal grounds and applicable rights await legal review. No basis for processing real bank data has been established. Review this notice for changes before reuse.",
    ],
  ],
  "terms-and-conditions": [
    "Terms and Conditions",
    [
      "Evaluation",
      "Use this free demonstration only if authorized to evaluate it and able to accept applicable terms. If you disagree, stop using it. Eligibility and formal acceptance procedures await owner review.",
    ],
    [
      "Responsibilities",
      "Protect the session and end it when finished. Where accounts are enabled, sign out when you finish. Use only fictional inputs you have permission to process. Do not disclose confidential data, access other sessions, interfere with service or act on real systems.",
    ],
    [
      "Ownership",
      "You retain rights in your inputs. The repository license and third-party notices govern the software and included materials. No confidential processing agreement is offered.",
    ],
    [
      "Human decisions",
      "AI may interpret questions. Results depend on incomplete evidence. You remain responsible for professional judgment and validation. Decision support cannot guarantee compliance, predict losses or prevent incidents.",
    ],
    [
      "Availability and changes",
      "Access may be suspended for safety, maintenance or misuse. Sessions expire. No uptime commitment applies. End your session to stop. Mandatory rights under applicable law remain unaffected. Liability limits, dispute procedures, jurisdiction and operator contact need legal review. Ask the organizer who provided access about changes and review this version before reuse.",
    ],
  ],
  "cookie-policy": [
    "Cookie Policy",
    [
      "Inventory",
      "The guest demo needs no cookies. With accounts enabled, the API sets a necessary HttpOnly sign-in cookie (__Host-nexus, or nexus_local during loopback testing) for up to one hour. Sign out to revoke it. Switching themes stores only the chosen colour scheme in local storage (nexus.theme) until you clear site data. No register or access token is saved there.",
    ],
    [
      "Session access",
      "The browser keeps a short-lived credential in working memory and sends it in an authorization header. End session revokes current access. See the Privacy Policy for server records and downloads.",
    ],
    [
      "Preferences",
      "There are no optional advertising, analytics, replay or personalization trackers to accept, reject or withdraw. Motion follows your device setting. External sites have separate policies. Review consent and jurisdiction before adding any integration.",
    ],
  ],
  "refund-policy": [
    "Refund and Cancellation Policy",
    [
      "No charges",
      "This synthetic demo collects no payments. There are no subscriptions, paid trials, payment gateways, renewals, cancellation fees or purchased plans. There is no charge to refund.",
    ],
    [
      "Leaving",
      "Use End session and close the page. No billing cancellation is needed. Ask the organizer who supplied access about any concerns. Future paid services require separate approved terms.",
    ],
  ],
};
export const getStaticPaths: GetStaticPaths = async () => ({
  paths: Object.keys(policies).map((policy) => ({ params: { policy } })),
  fallback: false,
});
export const getStaticProps: GetStaticProps = async ({ params }) => ({
  props: { slug: params!.policy },
});
export default function Policy({ slug }: { slug: string }) {
  const [title, ...sections] = policies[slug];
  return (
    <>
      <Head>
        <title>{title + " · NEXUS"}</title>
        <meta
          name="description"
          content={title + " for the NEXUS synthetic demonstration"}
        />
        <link rel="icon" href="/nexus.svg" />
      </Head>
      <a className="skip" href="#policy">
        Skip navigation
      </a>
      <main id="policy" className="policy">
        <nav className="chips" aria-label="Return links">
          <a href="/">NEXUS home</a>
          <a href="/dashboard#Overview">Return to Overview</a>
        </nav>
        <p className="orange">Synthetic demo · Draft 1 · 19 December 2026</p>
        <h1>{title}</h1>
        <p>Effective date pending owner and legal approval.</p>
        {slug === "privacy-policy" && (
          <p>
            <b>AI processing</b> · The public demo plans offline. In a local
            demo, an enabled cloud provider may receive your question.
          </p>
        )}
        {slug === "terms-and-conditions" && (
          <p>
            <b>Use fictional data only.</b> Keep real bank records and personal
            details out of the demo.
          </p>
        )}
        {slug === "cookie-policy" && (
          <p>
            <b>Saved on this device</b> · Theme preference
            <br />
            <b>Temporary</b> · Session access in browser memory
          </p>
        )}
        {sections.map(([label, copy]) => (
          <section key={label}>
            <h2>{label}</h2>
            <p>{copy}</p>
          </section>
        ))}
        <footer>
          {Object.entries(policies).map(([id, [name]]) => (
            <a
              key={id}
              href={"/" + id}
              aria-current={id === slug ? "page" : undefined}
            >
              {name}
            </a>
          ))}
        </footer>
      </main>
    </>
  );
}
