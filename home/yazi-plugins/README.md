# Vendored Yazi plugins

These two plugins are copied from immutable upstream commits so the Yazi
configuration does not depend on a mutable plugin registry or an extra flake
input.

- `what-size`: [pirafrank/what-size.yazi](https://github.com/pirafrank/what-size.yazi), commit `777460d62ca69f111ccf96a971f3ab91eb2c497c`.
  Calculates the size of the current selection, or the working directory when
  there is no selection. Upstream license: MIT.
- `exifaudio`: [Sonico98/exifaudio.yazi](https://github.com/Sonico98/exifaudio.yazi),
  commit `4506f9d5032e714c0689be09d566dd877b9d464e`. Shows audio metadata and
  embedded cover art using ExifTool. MediaInfo is optional upstream and is not
  installed by this workstation profile. Upstream license: MIT.

Update either plugin only by deliberately changing its vendored files and
this provenance record together.
