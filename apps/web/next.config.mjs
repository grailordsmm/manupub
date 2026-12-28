export default {
  output: "export",
  // Writes about/index.html, which any static server can find at /about/.
  trailingSlash: true,
  // The repository has its own AGENTS.md. Next.js would add another.
  agentRules: false,
  experimental: { agentUpgrade: false },
  devIndicators: false,
  images: { unoptimized: true },
};
