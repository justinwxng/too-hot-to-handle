![Too Hot to Handle — Mochi and Sora race from sunshine to snow](docs/banner.png)

**Too Hot to Handle** is a MacBook fan speed monitor and controller for [Omarchy](https://omarchy.org/).

Mochi packed snacks. Sora packed skis. As the fans speed up, their stroll becomes a sprint. Above **5,000 RPM**, the trail turns to snow. Turns out Sora was right.

<p align="center">
  <img src="docs/preview-light.png" width="48%" alt="Summer valley scene below 5,000 RPM" />
  <img src="docs/preview-dark.png" width="48%" alt="Winter ski scene above 5,000 RPM" />
</p>

## Install

Requires Omarchy 4.5+, Python 3, PolicyKit (`pkexec`), and a running [mbpfan](https://github.com/linux-on-mac/mbpfan) service with `applesmc` and `coretemp`.

On GitHub, copy this repository’s **Code → HTTPS** URL. Then run:

```bash
omarchy plugin add --enable
```

Paste the URL when prompted. `omarchy plugin install` is the same command.

After installing or updating the plugin, install the **root-only curve helper** once. Switching Normal / Max rewrites `/etc/mbpfan.conf` and restarts mbpfan:

```bash
cd ~/.config/omarchy/plugins/too-hot-to-handle.fans
sudo ./scripts/install-set-fan-mode.sh
```

Switching curves needs PolicyKit approval in the password prompt. The panel never runs a script from your home directory as root—only the fixed helper under `/usr/local/libexec/too-hot-to-handle/`.

If you previously installed by hand, remove that copy first. For private repositories, Git needs access to clone over HTTPS.

- **Update:** `omarchy plugin update too-hot-to-handle.fans` then re-run `sudo ./scripts/install-set-fan-mode.sh`
- **Uninstall:** `omarchy plugin remove too-hot-to-handle.fans`

Removing the plugin does not delete `/usr/local/libexec/too-hot-to-handle/`. Remove that directory separately if you no longer want the helper.

## Usage

- Hover over the bar icon for fan speeds and CPU temperature.
- Click the icon to open the popup. Escape closes it.
- Open the popup to see each fan’s RPM, percentage and animated trail.
- Switch between **Normal** and **Max** fan curves with a click or press `N` / `M`.
- Press `T` to switch light and dark appearance, except while the fans are above 5,000 RPM.

## License

[MIT](LICENSE)
