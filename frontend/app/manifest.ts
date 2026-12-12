import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "GU ThesisTrack — Research Lifecycle & Thesis Governance",
    short_name: "ThesisTrack",
    description: "Prototype — Proposed for Ghazi University. Postgraduate thesis lifecycle and governance.",
    start_url: "/",
    display: "standalone",
    background_color: "#0B1929",
    theme_color: "#10243A",
    icons: [
      {
        src: "/gu-logo.png",
        sizes: "162x150",
        type: "image/png",
        purpose: "any",
      },
    ],
  };
}
