# mareSi updater

Downloads the bathing areas from the Ministero della Salute's Portale Acque
every day and publishes them in `data/`:

- `data/latest.db` and `data/json/latest.json`: every area with its latest analysis
- `data/updates.json`: the changes between one update and the next, for the apps of 2022
- The daily snapshots from 2022 to 1 December 2026 (`data/db/<date>.db` and
  `data/json/<date>.json`) are on the
  [`archive`](https://github.com/gabacode/mareSi_updater/tree/archive) branch; the
  history now lives in `data/maresi.db`
- `data/minified.json`: the list of areas with their simplified shapes
- `data/maresi.db`: every area with its EU bathing water code (`codiceEU`) and the
  time it last changed (`aggiornamento`), and every analysis by date (`analyses`)

### Code

`update.py` and `diff.py` are the entry points. Each country has its own
folder in `countries/`: Italy is `countries/it`, with the Portale Acque client,
the list of areas and the files for the apps. `maresi.py` writes
`data/maresi.db`.

### Run locally

Needs Python 3.10+ and Node.js 20.11+.

```
make install
make update
make diff
```

`python3 update.py --limit 20` fetches only the first 20 areas (nothing is
removed in that case), `python3 update.py --minify` only refreshes the list
of areas, and `--verbose` also lists the codes of the areas added, removed or
redrawn.

### Run with Docker

```
make image
make auto
```
