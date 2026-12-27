import { useEffect } from "react";
import Welcome from "./welcome";

export default function Start() {
  useEffect(() => {
    // Older bookmarks used root fragments for dashboard views.
    function followBookmark() {
      const { hash, search } = window.location;
      const assistant = new URLSearchParams(search).get("assistant") === "open";
      if (assistant || (hash && !document.getElementById(hash.slice(1)))) {
        window.location.replace("/dashboard" + search + hash);
      }
    }
    followBookmark();
    window.addEventListener("hashchange", followBookmark);
    return () => window.removeEventListener("hashchange", followBookmark);
  }, []);

  return <Welcome />;
}
