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

## Frontend development

Point Home Assistant at a local frontend checkout by setting
`frontend.development_repo` in the generated `configuration.yaml`:

```bash
uvx --from git+https://github.com/balloob/empty-hass empty-hass \
  --frontend-dev-repo /path/to/frontend
```
