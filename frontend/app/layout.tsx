import "@fontsource-variable/inter/index.css";
import "@fontsource/ibm-plex-mono/latin-400.css";
import "./globals.css";
export const metadata = {
  title: "OpsPilot AI • Incident console",
  description: "Monitor and recover simulated services with Graftcode MCP.",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
