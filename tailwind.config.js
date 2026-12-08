// Builds app/static/tailwind.css so pages look right with no internet (see docs/02 Stage 8).
// Rebuild after adding new classes:  npx tailwindcss@3 -c tailwind.config.js -o app/static/tailwind.css --minify
module.exports = {
  content: ["./app/**/*.html", "./app/**/*.py"],
  theme: { extend: {} },
  plugins: [],
};
