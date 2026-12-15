const createNextIntlPlugin = require("next-intl/plugin");

const withNextIntl = createNextIntlPlugin("./i18n/request.ts");

/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "standalone",
  poweredByHeader: false,
  // Rasm optimallashtiruvchi ishlatilmaydi - uning endpointi ham ochiq turmasin.
  images: { unoptimized: true },
};

module.exports = withNextIntl(nextConfig);
