# Holy Hub Electron Bridge Contract

The Electron/web shell talks to Python through a narrow allowlisted bridge. The
frontend must not import Python modules or depend on backend internals directly.

## JSON envelope

Every method returns:

```json
{
  "ok": true,
  "data": {},
  "error": null,
  "meta": {
    "method": "app.getAppStatus",
    "timestamp": 0,
    "bridgeVersion": "0.1.0"
  }
}
```

Errors use the same envelope:

```json
{
  "ok": false,
  "data": null,
  "error": {
    "code": "METHOD_NOT_ALLOWED",
    "message": "Human-readable explanation",
    "details": {}
  },
  "meta": {}
}
```

## Implemented first-pass methods

- `app.getAppStatus`
- `app.getActivity`
- `app.getSystemStats`
- `hub.getModules`
- `hub.getReadyModules`
- `assistant.getStatus`
- `assistant.getSettings`
- `music.getStatus`
- `profiles.getStatus`
- `network.getStatus`
- `remote.getStatus`

## Planned methods

- `assistant.sendTextCommand`
- `assistant.updateSettings`
- `music.getLibrary`
- `music.playTrack`
- `music.pauseResume`
- `music.nextTrack`
- `music.previousTrack`
- `music.seek`
- `music.setVolume`
- `music.setOutputDevice`
- `music.searchOnline`
- `music.downloadOnline`
- `profiles.getWorkApps`
- `profiles.getSteamGames`
- `profiles.launchWorkApp`
- `profiles.launchSteamGame`
- `profiles.activateWorkProfile`
- `profiles.activateGameProfile`
- `network.getVpnRoutes`
- `network.enableVpn`
- `network.disableVpn`
- `network.getZapretStrategies`
- `network.installZapretStrategy`
- `network.removeZapretServices`
- `remote.startMobileServer`
- `remote.stopMobileServer`
- `remote.startCloudflareTunnel`
- `remote.stopCloudflareTunnel`
- `remote.publishGitHubMobileLink`
- `remote.startVpsRelay`
- `remote.stopVpsRelay`

Action methods must validate inputs against backend-derived allowlists before
they are wired to real side effects.
