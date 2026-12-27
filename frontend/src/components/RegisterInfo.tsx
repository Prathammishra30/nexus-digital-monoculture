import { useRef, useState } from "react";
import { Building2, Fingerprint, Copy, X } from "lucide-react";
import type { Workspace } from "../services/api";

export function RegisterInfo({
  w,
  go,
}: {
  w: Workspace;
  go: (page: string) => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const [title, setTitle] = useState("");
  const [message, notify] = useState("");
  const sample = w.dataset === "register-v1";
  const name = sample ? "Co-operative banks" : "Uploaded register";
  const hash = w.graph.snapshot_hash;
  const synthetic = w.classification === "SYNTHETIC";
  function open(heading: string) {
    setTitle(heading);
    notify("");
    ref.current?.showModal();
  }
  function visit(page: string) {
    ref.current?.close();
    go(page);
  }
  return (
    <>
      <button
        className="plain dataset"
        aria-haspopup="dialog"
        onClick={() => open("Active register")}
      >
        <Building2 />
        {name}
      </button>
      <button
        className="tag purple originBadge"
        aria-haspopup="dialog"
        onClick={() => open("Data origin")}
      >
        {synthetic ? "SYNTHETIC" : "UNVERIFIED"}
      </button>
      <button
        className="plain hash"
        aria-haspopup="dialog"
        title="Version and snapshot ID"
        onClick={() => open("Dataset version")}
      >
        <Fingerprint />
        {hash.slice(0, 8)}
      </button>
      <dialog
        className="registerInfo"
        ref={ref}
        aria-labelledby="datasetHeading"
      >
        <div className="row">
          <h2 id="datasetHeading">{title}</h2>
          <button
            aria-label="Close dataset details"
            onClick={() => ref.current?.close()}
          >
            <X />
          </button>
        </div>
        <h3>
          {name} · {w.dataset}
        </h3>
        <p>
          {Object.keys(w.summary.institutions).length} banks ·{" "}
          {w.summary.service_count} services · {w.graph.nodes.length} nodes ·{" "}
          {w.graph.edges.length} links
        </p>
        {sample ? (
          <>
            <p>
              SYNTHETIC · The sample pairs fictional numbered banks with
              services, generic providers and hosting regions in a fixed CSV.
              Repeated providers create shared dependencies. No real bank was
              scanned.
            </p>
            <code>datasets/samples/coop_banks_demo.csv</code>
          </>
        ) : (
          <p>
            This register was supplied in this session. Its origin and
            completeness have not been independently verified.
          </p>
        )}
        <h3>Graph snapshot</h3>
        <p>
          This identifier describes the graph contents. The header shows its
          first eight characters.
        </p>
        <code>{hash}</code>
        <button
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(hash);
              notify("Snapshot ID copied.");
            } catch {
              notify(
                "Clipboard unavailable. Select and copy the full ID above.",
              );
            }
          }}
        >
          <Copy />
          Copy ID
        </button>
        <span role="status">{message}</span>
        <h3>Available datasets</h3>
        <p>
          The bank register is the only bundled portfolio. The backup example
          uses a separate UPI service fixture.
        </p>
        <div className="chips">
          <button onClick={() => visit("Data Sources")}>Data Sources</button>
          <button onClick={() => visit("Mitigation")}>
            Backup example · complete-v2
          </button>
        </div>
      </dialog>
    </>
  );
}
