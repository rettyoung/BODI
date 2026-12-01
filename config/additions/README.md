# Watch-list additions

One small YAML file per batch, merged into `config/watchlist.yaml` by the collector and the tracker scripts:

```yaml
dockets: {LA: ["U-38035"], FERC: ["ER27-126"]}
parties: ["EdgeConneX"]
```

Only `dockets` and `parties` are read. Files are created by the `watch-additions` workflow from an issue the
repository owner opens (the weekly email carries a prefilled link), or by hand. Fold them into
`config/watchlist.yaml` and delete them whenever the main list is next edited.
