import type { AppProps } from "next/app";
import { Component, ReactNode } from "react";
import "@fontsource-variable/inter/index.css";
import "../tokens.css";
import "../styles.css";
import "../interactions.css";
import "../submission.css";
import "../overview.css";
import "../observatory.css";
import "../components/theme/eclipse.css";
class Boundary extends Component<{ children: ReactNode }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  render() {
    return this.state.failed ? (
      <main role="alert">
        <h1>Workspace unavailable</h1>
        <p>
          Could not display this response. Reload to start a fresh synthetic
          session.
        </p>
        <button onClick={() => location.reload()}>Reload</button>
      </main>
    ) : (
      this.props.children
    );
  }
}
export default function App({ Component, pageProps }: AppProps) {
  return (
    <Boundary>
      <Component {...pageProps} />
    </Boundary>
  );
}
