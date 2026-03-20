# empty-hass

Run Home Assistant with a pre-onboarded empty configuration.

## Usage

```bash
uvx --from git+https://github.com/balloob/empty-hass empty-hass
```

This will:
1. Create a temporary configuration directory
2. Initialize it with Home Assistant's default configuration
3. Apply a pre-onboarded configuration overlay (skips the onboarding wizard)
4. Start Home Assistant

**Login:** username `test`, password `test`

**Long lived access token:**

```
eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiIyZWZkZGJjZmY0MzQ0NGRlYmUyMDhkNDUyM2RlNTIwMSIsImlhdCI6MTc2OTI4MjkyNiwiZXhwIjoyMDg0NjQyOTI2fQ.ZYSmLdcv5EfGCXrwO2Nd6bxHrxxU-7ieuE0ySwurU9A
```

## Screenshots

Capture screenshots for a route in mobile, iPad, and desktop layouts, in both
light and dark mode:

```bash
uvx --from git+https://github.com/balloob/empty-hass empty-hass-screenshot /lovelace/default_view
```

The screenshots are written to the current working directory.

Install a Playwright browser once before using it:

```bash
python -m playwright install chromium
```
