# Compatibility

What c4studio promises to keep working from one release to the next, and
how something is retired when it has to go.

c4studio follows [semantic versioning](https://semver.org/). From 1.0, a
release that breaks anything listed under *Covered* below is a new major
version. Until 1.0, a minor release (0.9 to 0.10) may still break things,
but every break is listed in the [upgrade guide](MIGRATION.md) with
what to do about it, and the retirement rules below already apply.

## Covered

These are the parts you build on. A patch or minor release keeps them
working; new things may be added beside them.

- **Your files.** Structurizr DSL and workspace JSON that c4studio reads
  today keeps reading the same way. So do FINOS CALM architectures, at
  the CALM releases already supported, and their mapping files. The
  `c4studio.*` properties keep their meaning.
- **Diagrams, in substance.** The same model shows the same elements,
  relationships and boundaries. Exact placement is *not* covered: a better
  layout or a wrapped label can move a box. Positions you saved in a layout
  file are kept.
- **Layout files.** A layout file written by an older release still loads.
  New kinds of saved state are added alongside; an existing one keeps its
  shape.
- **The command line.** Command names, options, and what an exit code
  means. The fields in `--json` output: new fields may appear, so read
  the fields you need and ignore the rest.
- **Model rules and lint configuration.** The schema file format, the
  `c4 lint` configuration file and the names of the built-in rules.
  A new built-in rule may be added in a minor release, and it can make
  `c4 lint` report something it did not before. If that matters in your
  CI, pin the version.
- **Publishing.** The template format (`template.yaml`, its section kinds
  and options), the theme format, and the configuration keys that choose
  them. The bundled templates and themes keep their names. Their look may
  change.
- **The configuration file.** Its keys and their meaning.
- **The GitHub Action.** Its inputs and outputs.
- **The Python API.** What the [Python API](../website/content/python-api.md) page shows:
  the parsers, the model types, the generators, and the lint, impact,
  render and publish entry points used there. A public name keeps working;
  new optional parameters and fields may be added.

## Not covered

These may change in any release, and the upgrade guide says so when a
change is likely to be noticed:

- the Studio's HTTP API, which serves the Studio and is not designed for
  other programs;
- the HTML, CSS and script structure of a published site beyond what a
  template or theme sets, and the attributes inside a rendered SVG;
- wording of messages and warnings (their codes are covered where they
  are documented);
- anything in the Python package that the Python API page does not show;
- the exact pixels of a diagram, as above.

## How something is retired

Nothing covered disappears without warning:

1. **Deprecated in a minor release.** It keeps working and prints a
   warning that names its replacement, and the upgrade guide lists it.
2. **Kept for at least one more minor release.**
3. **Removed in the next major release** (before 1.0, at the earliest in
   the minor release after the one that deprecated it), listed in the
   upgrade guide.

A security fix is the one exception: if keeping a behaviour would leave
people exposed, it changes in the next release, and the upgrade guide
explains why.

## Supported versions

Fixes go into the latest minor release. Python 3.13 and later are
supported. Dropping a Python version counts as a break.
