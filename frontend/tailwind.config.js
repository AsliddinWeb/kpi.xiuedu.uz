// CSS o'zgaruvchili ranglarda ham shaffoflik (masalan, bg-accent/20) ishlashi uchun.
const color = (name) => `color-mix(in srgb, var(${name}) calc(<alpha-value> * 100%), transparent)`;

/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: "class",
  content: ["./app/**/*.{js,ts,jsx,tsx,mdx}", "./components/**/*.{js,ts,jsx,tsx,mdx}", "./lib/**/*.ts"],
  theme: {
    extend: {
      colors: {
        bg: color("--bg"),
        surface: color("--surface"),
        "surface-alt": color("--surface-alt"),
        "surface-glass": color("--surface-glass"),
        border: color("--border"),
        accent: color("--accent"),
        "accent-soft": color("--accent-soft"),
        "text-1": color("--text-1"),
        "text-2": color("--text-2"),
        "text-3": color("--text-3"),
        success: color("--success"),
        "success-soft": color("--success-soft"),
        danger: color("--danger"),
        "danger-soft": color("--danger-soft"),
        warning: color("--warning"),
        "warning-soft": color("--warning-soft"),
        // Ota elementdagi --tone rangi: yo'nalish rangi (lib/tones.ts)
        tone: color("--tone"),
        "sidebar-bg": color("--sidebar-bg"),
        "sidebar-bg-2": color("--sidebar-bg-2"),
        "sidebar-border": color("--sidebar-border"),
        "sidebar-text": color("--sidebar-text"),
        "sidebar-text-active": color("--sidebar-text-active"),
        "sidebar-hover": color("--sidebar-hover-bg"),
        "sidebar-active": color("--sidebar-active-bg"),
        "sidebar-accent": color("--sidebar-accent"),
      },
      borderRadius: {
        xl: "var(--radius-xl)",
        lg: "var(--radius-lg)",
        DEFAULT: "var(--radius)",
        sm: "var(--radius-sm)",
      },
      boxShadow: {
        sm: "var(--shadow-sm)",
        soft: "var(--shadow-soft)",
        lift: "var(--shadow-lift)",
        lg: "var(--shadow-lg)",
      },
      transitionTimingFunction: { DEFAULT: "var(--ease)" },
      fontFamily: {
        sans: ["var(--font-sans)", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
