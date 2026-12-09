Stockfish.js 19 (lite, single-threaded WASM build) by Nathan Rugg / Chess.com, based on Stockfish
by the Stockfish developers. Licensed under the GNU GPL v3 (see COPYING.txt in this folder).

Source code and build scripts: https://github.com/nmrugg/stockfish.js  (release v19.0.0)
Stockfish: https://github.com/official-stockfish/Stockfish
These two files are unmodified copies of stockfish-19-lite-single.js and stockfish-19-lite-single.wasm
from the "stockfish" npm package, version 19.0.0.

Also served from this folder (not committed, about 99 MB): stockfish-19-single.js and
stockfish-19-single.wasm, the full single-threaded build of the same package (version 19.0.1).
scripts/copy-stockfish.mjs copies them from node_modules before `npm run dev` and `npm run build`.
Desktop browsers start on the lite engine, download the full one in the background and switch to it
between searches (see lib/engine/browserEngine.ts).
