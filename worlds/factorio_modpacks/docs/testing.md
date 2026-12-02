# Factorio Modpacks end-to-end test

The end-to-end test generates a Bob's Factorio seed, stages the generated mod alongside the Bob's mod archives, starts a local Archipelago server, and launches the Factorio bridge with a headless Factorio server. It passes only after the generated mod reports its slot information and the Archipelago server authenticates the Factorio client.

The test is opt-in because it requires a local Factorio installation and Bob's mod archives. It uses temporary output, mod, configuration, save, and user-data directories, and terminates the local processes when the test ends. It does not automate the graphical Factorio UI or a player joining the Factorio server.

Configure the executable and mod archive directory, then run:

```bash
. .venv/bin/activate
AP_FACTORIO_E2E=1 \
FACTORIO_E2E_EXECUTABLE=/path/to/factorio/bin/x64/factorio \
FACTORIO_E2E_MODS_DIR=/path/to/factorio_mods/test_mods \
pytest -q worlds/factorio_modpacks/test/test_end_to_end.py
```

`FACTORIO_E2E_MODS_DIR` may point directly to the directory containing Bob's `.zip` mods or to a parent directory containing a `Bob's` subdirectory. Any available `mod-settings.dat` is staged as well. The test discovers the minimum Factorio version from the generated mod metadata and fails with a clear message if the executable is too old.

Without `AP_FACTORIO_E2E=1`, the test is skipped, so it does not affect the normal fast test suite.

The current Bob's test assets expose a pack-data/runtime mismatch: the generated progressive mining technology list includes `mining-productivity-4`, but the supplied Factorio/Bob's mods do not define that technology. The end-to-end test currently fails during Factorio data loading for this reason; update the Bob's pack data to match the installed mods before expecting the full run to pass.
