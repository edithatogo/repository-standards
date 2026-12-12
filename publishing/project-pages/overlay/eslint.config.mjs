// Scope checks to the template-owned entrypoint; preserve bundled vendor code.
export default [
  {
    files: ["static/js/index.js"],
    languageOptions: {
      ecmaVersion: 2022,
      sourceType: "script",
      globals: {
        window: "readonly",
        document: "readonly",
        $: "readonly",
        bulmaCarousel: "readonly",
        bulmaSlider: "readonly",
      },
    },
    rules: {
      "no-undef": "error",
      "no-unused-vars": "error",
      "no-unreachable": "error",
      "no-constant-condition": "error",
      "valid-typeof": "error",
    },
  },
];
