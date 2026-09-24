/**
 * ESLint flat config for products/chat/web (Vite + React + TypeScript).
 * Minimal, permissive: allows console.log, no unused-vars as error.
 * Uses recommended JS rules only (no external plugins required to parse).
 */
export default [
  {
    ignores: [
      "node_modules/**",
      "dist/**",
      "build/**",
      "../../../deploy/firebase/public-chat/**",
      "coverage/**",
    ],
  },
  {
    files: ["**/*.{js,mjs,cjs,ts,mts,cts,tsx,jsx}"],
    languageOptions: {
      ecmaVersion: "latest",
      sourceType: "module",
      globals: {
        console: "readonly",
        window: "readonly",
        document: "readonly",
        navigator: "readonly",
        localStorage: "readonly",
        sessionStorage: "readonly",
        fetch: "readonly",
        setTimeout: "readonly",
        clearTimeout: "readonly",
        setInterval: "readonly",
        clearInterval: "readonly",
        URL: "readonly",
        Blob: "readonly",
        FileReader: "readonly",
        Notification: "readonly",
      },
    },
    rules: {
      "no-console": "off",
      "no-unused-vars": ["warn", { argsIgnorePattern: "^_", varsIgnorePattern: "^_" }],
      "no-undef": "off",
      "no-redeclare": "warn",
      "no-debugger": "warn",
    },
  },
];
