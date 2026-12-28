# Nooken plugin template

Island Field Kit is an installable example for the **Nooken Plugin API** on **Nooken 0.1.0-beta or later**. It uses the shared Rust SDK and adds a signal beacon, a small playable robot, wearables, a file viewer, and a command. Two companion ZIPs show how to customize the plugin palette and the game's shared interface. [Download the sample ZIPs](https://github.com/nooken-dev/plugin-template/releases/latest)

## Try it in Nooken

Open **Settings → Integrations → Plugins → Install from ZIP…**, choose `field-kit.zip`, review its permissions, and enable **Island Field Kit**. Open its entry in Plugins.

| Try this | What it exercises |
| --- | --- |
| Enable the plugin and choose **Run** beside **Test signal** | The `enabled` and `command` events, notifications, and the built-in `star_chime` sound. |
| Choose **Place nearby** beside **Signal beacon** and **Pip figurine** | A static GLB model and a static character. |
| Choose **Preview** beside **Pip the survey bot**, then **Play as character**. Walk, run, sit down, and use the phone while seated. | A playable GLB with all 26 required clips, five optional seated loops, and attachment markers. Use the same picker to return to Kitt. |
| Choose **Wear** beside either wrist badge or the visor | The `left_wrist`, `right_wrist`, and `head` sockets. |
| Import `field-note.nooknote` from an empty Pockets slot, place it on the island, and open **File details** with right-click or **F**. Choose **Read field note**. | The `.nooknote` file viewer and the `file_open` event. Nooken sends up to 8 KiB from the island copy. The guest decodes and displays the first 192 bytes as text. [Sample note](field-note.nooknote) |
| Enter or leave an interior, then use an island object such as a chair | `area_entered` and `item_used` show notifications. |
| Return to the island and wait for the HUD line to appear | `interval` updates the HUD with CPU use and free memory and disk space. The guest labels unavailable readings and receives only aggregate metrics. |
| Press and drag across open ground, then release after moving at least 32 pixels | `walking_path_drawn` receives the sampled coordinates and shows a notification when the endpoints are far enough apart. |
| Set the game language to **Português (Brasil)** and reopen the plugin and note | The manifest translates names and fixed notices. The WASM guest uses the locale for the dynamic HUD and viewer title. |

Placed models and wearables are session displays. Disabling Field Kit clears these displays and the HUD line. Nooken remembers the selected playable character for the profile and uses Kitt while Pip is unavailable.

### Companion themes

- **Field Kit Dusk Colors** changes Field Kit’s palette. Enable it alongside Field Kit and reopen the note to see the indigo palette in both appearances. It targets `example.island-field-kit` by ID. [Palette manifest](themes/field-kit-colors/plugin.json)
- **Field Kit Interface** changes shared controls. Enable it, then open Settings and move keyboard focus across a button. It gives shared controls teal focus rings and larger captions. The recipe also sets a heading font, the Find icon, menu and HUD layout, and button geometry. [Interface manifest](themes/field-kit-interface/plugin.json) · [Geist font license](themes/field-kit-interface/LICENSE.txt)

## Build the ZIPs

Install Python 3.10+ and Rust 1.94+ with Rustup. Cargo fetches the [`nooken` SDK](https://crates.io/crates/nooken) from crates.io. Run these commands from the checkout.

```sh
rustup target add wasm32-unknown-unknown
python3 build.py
```

The build writes `field-kit.zip`, `field-kit-colors.zip`, and `field-kit-interface.zip` under `dist/`. Pass a package name such as `python3 build.py field-kit-interface` to build just that ZIP. Both companion themes build with Python alone. Install a new build from ZIP and review its permissions again.

To exercise the compiled Wasm ABI and all seven events outside Nooken, run `node tests/smoke.mjs` after building Field Kit. [Smoke check](tests/smoke.mjs)

## Make your own plugin

1. Start with a unique dotted ID, set `api` to `1`, and set `min_game_version` to the first Nooken release that supports your features. Keep contribution IDs stable across updates. Remove contributions, events, and permissions you do not need. `plugin.json` goes at the ZIP root. [Field Kit manifest](field-kit/plugin.json) · [Package format](https://github.com/nooken-dev/nooken/blob/main/docs/Plugins.md#package-format)
2. Implement `Plugin::on_event` and match on the SDK's `Event` enum. Use `contribution_ids!` to match your command and viewer enums to the manifest, or `NoContribution` for an unused category. Return a `Reply` with the effects you need and declare the events you subscribe to. Request permissions if the plugin reads system metrics or file previews. `export_plugin!` supplies the Wasm entry points. [Rust guest](guest/src/lib.rs) · [SDK guide](https://github.com/nooken-dev/nooken/tree/main/sdk/rust)
3. Replace a generated asset by putting a file at the declared path under `field-kit/`, or edit the generator. Use a self-contained static GLB for props, figurines, and wearables. Export a separate playable GLB with the required animations and optional socket markers. [Asset generator](tools/assets.py) · [Character export guide](https://github.com/nooken-dev/nooken/blob/main/docs/CharacterAnimations.md)
4. Build and reinstall the ZIP. Include only the manifest, referenced assets, and any license or package readme. Enable the interface recipe from its own ZIP. [Build script](build.py) · [Interface recipes](https://github.com/nooken-dev/nooken/blob/main/docs/Plugins.md#interface-recipes)

## Trusted Godot extension

The separate **Field Kit Source Demo** shows the build-time `activate(app, host)` and `deactivate()` lifecycle. It registers a walking-path hook and logs the sample count. This path uses Nooken's internal Godot interfaces and runs with the game's access. [Source manifest](local-extensions/field_kit_demo/manifest.json) · [Entry point](local-extensions/field_kit_demo/godot/plugin.gd)

From a Nooken source checkout with the Linux build prerequisites installed, point the launcher at this repository's `local-extensions` directory. Use a disposable profile for development.

```sh
NOOKEN_LOCAL_PLUGINS=/absolute/path/to/plugin-template/local-extensions \
NOOKEN_EXTERNAL_PLUGINS=all bash scripts/launch/linux.sh
```

Open **Settings → Integrations → Plugins** and enable **Field Kit Source Demo** if needed. Draw a walking path and look for the extension's message in the game log. The source index links to first-party examples for locations, Builder kits, platform integrations, and plugins with custom UI. [Local build extensions](https://github.com/nooken-dev/nooken/tree/main/plugins#local-build-extensions) · [First-party plugin sources](https://github.com/nooken-dev/nooken/tree/main/plugins)
