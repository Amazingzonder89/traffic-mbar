/** STATIC_EXPORT=1 → plain static site (demo snapshot / CDN); otherwise Next server with ISR against the API. */
const isStatic = process.env.STATIC_EXPORT === "1";
export default {
  reactStrictMode: true,
  trailingSlash: true,
  poweredByHeader: false,
  ...(isStatic
    ? { output: "export", images: { unoptimized: true } }
    : { rewrites: async () => [{ source: "/data/:scope.json", destination: "/api/report/:scope" }] }),
};
