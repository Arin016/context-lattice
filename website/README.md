# Context Lattice website

The public product website for Context Lattice, built with React, vinext, and
the OpenAI Sites runtime.

## Development

Requires Node.js 22.13 or newer.

```bash
npm install
npm run dev
```

## Verification

```bash
npm run lint
npm test
```

`npm test` creates the production build and checks the server-rendered product
page, metadata, calls to action, and removal of starter-preview content.
