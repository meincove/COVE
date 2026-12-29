import path from "path";
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  images: {
    remotePatterns: [
      {
        protocol: "https",
        hostname: "images.pexels.com",
        port: "",
        pathname: "/**",
      },
      {
        protocol: "https",
        hostname: "res.cloudinary.com",
        port: "",
        pathname: "/**",
      },
      {
        protocol: "http",
        hostname: "localhost",
        port: "8000",
        pathname: "/**",
      },
      {
        protocol: "http",
        hostname: "127.0.0.1",
        port: "8000",
        pathname: "/**",
      },
      {
        protocol: "https",
        hostname: "via.placeholder.com",
        port: "",
        pathname: "/**",
      },
      {
        protocol: "http",
        hostname: "127.0.0.1",
        port: "8001",
        pathname: "/media/**",
      },
      {
        protocol: "http",
        hostname: "localhost",
        port: "8001",
        pathname: "/media/**",
      }
    ],
  },

  transpilePackages: [
    "@dnd-kit/core",
    "@dnd-kit/sortable",
    "@dnd-kit/utilities",
    "@clerk/themes",
  ],

  // Resolves "multiple lockfiles" warning
  outputFileTracingRoot: path.join(__dirname, "../"),

  // Stripe's cancel link and older links use /checkout
  async redirects() {
    return [
      { source: "/checkout", destination: "/checkoutpage", permanent: false },
      // Hidden: the API refuses partner writes until partner accounts have real sign-in. Delete this line to bring the pages back.
      { source: "/partner-onboarding/:path*", destination: "/shopping", permanent: false },
    ];
  },

  typescript: {
    ignoreBuildErrors: true,
  },

  webpack(config) {
    config.module.rules.push({
      test: /\.(glsl|vs|fs|vert|frag)$/,
      exclude: /node_modules/,
      use: [
        { loader: "raw-loader" },
        { loader: "glslify-loader" },
      ],
    });

    config.resolve.alias = {
      ...(config.resolve.alias || {}),
      "@data": path.resolve(__dirname, "data"),
    };

    return config;
  },
};

export default nextConfig;
