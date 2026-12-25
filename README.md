![Too Hot to Handle — Mochi and Sora race from sunshine to snow](docs/banner.png)

**Too Hot to Handle** is a MacBook fan speed monitor and controller for [Omarchy](https://omarchy.org/).

Mochi packed snacks. Sora packed skis. As the fans speed up, their stroll becomes a sprint. Above **5,000 RPM**, the trail turns to snow. Turns out Sora was right.

<p align="center">
  <img src="docs/preview-light.png" width="48%" alt="Summer valley scene below 5,000 RPM" />
  <img src="docs/preview-dark.png" width="48%" alt="Winter ski scene above 5,000 RPM" />
</p>

## Install

Requires Omarchy, Python 3 and a running [mbpfan](https://github.com/linux-on-mac/mbpfan) service with `applesmc` and `coretemp`.

On GitHub, copy this repository’s **Code → HTTPS** URL. Run the command below in a terminal and paste the URL when prompted:

```bash
omarchy plugin install --enable
```

After installing or updating the plugin, install the **root-only curve helper** once (rewrites `/etc/mbpfan.conf` via `pkexec` when you switch Normal / Max):

```bash
cd ~/.config/omarchy/plugins/too-hot-to-handle.fans
sudo ./scripts/install-set-fan-mode.sh
```

Switching curves needs PolicyKit approval in the password prompt. The panel never runs a script from your home directory as root—only the fixed helper under `/usr/local/libexec/too-hot-to-handle/`.

If you previously installed by hand, remove that copy first. For private repositories, Git needs access to clone over HTTPS.

- **Update:** `omarchy plugin update too-hot-to-handle.fans` then re-run `sudo ./scripts/install-set-fan-mode.sh`
- **Uninstall:** `omarchy plugin remove too-hot-to-handle.fans`

## Features

- Hover over the bar icon for fan speeds and CPU temperature.
- Open the popup to see each fan’s RPM, percentage and animated trail.
- Switch between **Normal** and **Max** fan curves with a click or press `N` / `M` (rewrites `/etc/mbpfan.conf` and restarts mbpfan).

## License

[MIT](LICENSE)