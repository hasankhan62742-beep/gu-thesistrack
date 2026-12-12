import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "GU ThesisTrack — Research Lifecycle & Thesis Governance",
    short_name: "ThesisTrack",
    description: "Prototype — Proposed for Ghazi University. Postgraduate thesis lifecycle and governance.",
    start_url: "/",
    display: "standalone",
    background_color: "#0F1E3A",
    theme_color: "#192F59",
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
